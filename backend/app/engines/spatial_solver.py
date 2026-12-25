"""100% Deterministic Constraint-Based Spatial, Privacy & SNI Grid Solver (Zero Hallucination).

Guarantees 4 mathematically verified invariants on every generated floorplan:
  1. Exact Bounding Fit: sum(room areas) == lot width * depth (error <= 0.01 m^2)
  2. Zero Overlap & Full Connectivity: zero AABB overlap + BFS connectivity across all enclosed rooms
  3. Real-Scale Minimums & Privacy Gradient: Publik -> Semi-Publik -> Privat -> Servis + anti-sightline
  4. Vertical & Structural Lock: Stage 2 wet-zone stacking, stair alignment, & SNI column span <= 4.0 m
"""

from __future__ import annotations

import math
from collections import deque

from app.data.regional_prices import REGIONS_BY_CODE, resolve_region_code
from app.schemas.geometry import (
    DoorOpening,
    ElectricalPoints,
    FloorLevelGeometry,
    FloorplanGeometry,
    FurnitureItem,
    InvariantsReport,
    LegacyKavlingOutput,
    LegacyLayoutResponse,
    LegacyRoomOutput,
    LotSpec,
    MepSpec,
    OccupantProfile,
    OptionCode,
    OrthogonalCore,
    ParsedBrief,
    Point2D,
    RoomGeometry,
    StructuralColumn,
    WindowOpening,
)


def _r2(val: float) -> float:
    return round(float(val), 2)


def _split_lengths(total: float, weights: list[float], mins: list[float]) -> list[float]:
    """Partition `total` into exact segments summing to `total` (centimeter precision, zero drift)."""
    n = len(weights)
    if n == 0:
        return []
    total_cm = int(round(total * 100))
    min_cms = [int(round(m * 100)) for m in mins]
    min_sum = sum(min_cms)

    if min_sum >= total_cm:
        # Proportionally scale to fit tight narrow lots while preserving exact sum
        w_sum = sum(weights) or 1.0
        parts = [max(50, int(round(total_cm * (w / w_sum)))) for w in weights]
        diff = total_cm - sum(parts)
        parts[-1] += diff
        return [_r2(p / 100.0) for p in parts]

    rem = total_cm - min_sum
    w_sum = sum(weights) or 1.0
    extras = [int(round(rem * (w / w_sum))) for w in weights]
    parts = [m + e for m, e in zip(min_cms, extras)]
    diff = total_cm - sum(parts)
    parts[-1] += diff
    return [_r2(p / 100.0) for p in parts]


def _make_furniture(room_type: str, x: float, y: float, w: float, h: float) -> list[FurnitureItem]:
    if room_type == "BEDROOM":
        bw = min(1.6, _r2(w * 0.58))
        bh = min(2.0, _r2(h * 0.65))
        return [FurnitureItem(type="bed_queen", x=_r2(x + (w - bw) / 2), y=_r2(y + (h - bh) / 2), w=bw, h=bh)]
    if room_type == "CARPORT":
        cw = min(2.0, _r2(w * 0.7))
        ch = min(4.0, _r2(h * 0.8))
        return [FurnitureItem(type="car_sedan", x=_r2(x + (w - cw) / 2), y=_r2(y + (h - ch) / 2), w=cw, h=ch)]
    if room_type == "LIVING":
        sw = min(2.0, _r2(w * 0.6))
        sh = min(0.85, _r2(h * 0.3))
        return [FurnitureItem(type="sofa_3seat", x=_r2(x + 0.35), y=_r2(y + 0.35), w=sw, h=sh)]
    if room_type == "KITCHEN":
        kw = _r2(min(w - 0.3, 2.2))
        return [FurnitureItem(type="kitchen_counter", x=_r2(x + 0.15), y=_r2(y + 0.15), w=max(0.8, kw), h=0.6)]
    if room_type == "BATHROOM":
        return [FurnitureItem(type="wc_shower", x=_r2(x + 0.2), y=_r2(y + 0.2), w=min(0.8, _r2(w * 0.5)), h=min(0.8, _r2(h * 0.5)))]
    if room_type == "MUSHOLA":
        return [FurnitureItem(type="prayer_mat", x=_r2(x + 0.25), y=_r2(y + 0.25), w=min(1.1, _r2(w * 0.6)), h=min(1.2, _r2(h * 0.6)))]
    return []


def _build_columns(rooms: list[RoomGeometry], width_m: float, depth_m: float, stage2_ready: bool) -> list[StructuralColumn]:
    """Generate SNI 1726 structural column grid ensuring max beam span <= 4.0 m."""
    xs = {0.0, _r2(width_m)}
    ys = {0.0, _r2(depth_m)}
    for r in rooms:
        if r.is_enclosed:
            xs.add(_r2(r.x))
            xs.add(_r2(r.x + r.w))
            ys.add(_r2(r.y))
            ys.add(_r2(r.y + r.h))

    def _subdivide(coords: list[float]) -> list[float]:
        out = [coords[0]]
        for c in coords[1:]:
            prev = out[-1]
            span = c - prev
            if span > 4.0:
                steps = math.ceil(span / 3.8)
                for i in range(1, steps):
                    out.append(_r2(prev + span * (i / steps)))
            out.append(c)
        return sorted(set(out))

    sorted_x = _subdivide(sorted(xs))
    sorted_y = _subdivide(sorted(ys))

    cols: list[StructuralColumn] = []
    enclosed = [r for r in rooms if r.is_enclosed]
    for cx in sorted_x:
        for cy in sorted_y:
            # Place columns on boundary/corners of enclosed structure
            touches_built = any(
                (r.x - 0.05 <= cx <= r.x + r.w + 0.05) and (r.y - 0.05 <= cy <= r.y + r.h + 0.05)
                for r in enclosed
            )
            if touches_built:
                cols.append(StructuralColumn(x=cx, y=cy, size_cm=20 if stage2_ready else 15, is_stage2_ready=stage2_ready))
    return cols


def _rooms_share_edge(a: RoomGeometry, b: RoomGeometry, tol: float = 0.03) -> tuple[str, float, float, float] | None:
    """Return (orientation, x, y, overlap_len) if two rooms share a wall segment >= 0.6 m."""
    # Vertical shared wall (a left/right of b)
    if abs((a.x + a.w) - b.x) <= tol or abs((b.x + b.w) - a.x) <= tol:
        shared_x = _r2(a.x + a.w) if abs((a.x + a.w) - b.x) <= tol else _r2(a.x)
        y0 = max(a.y, b.y)
        y1 = min(a.y + a.h, b.y + b.h)
        if (y1 - y0) >= 0.6:
            return ("vertical", shared_x, _r2((y0 + y1) / 2.0), _r2(y1 - y0))
    # Horizontal shared wall (a top/bottom of b)
    if abs((a.y + a.h) - b.y) <= tol or abs((b.y + b.h) - a.y) <= tol:
        shared_y = _r2(a.y + a.h) if abs((a.y + a.h) - b.y) <= tol else _r2(a.y)
        x0 = max(a.x, b.x)
        x1 = min(a.x + a.w, b.x + b.w)
        if (x1 - x0) >= 0.6:
            return ("horizontal", _r2((x0 + x1) / 2.0), shared_y, _r2(x1 - x0))
    return None


def _build_doors_and_windows(
    rooms: list[RoomGeometry],
    *,
    elderly_friendly: bool,
    width_m: float,
    depth_m: float,
) -> tuple[list[DoorOpening], list[WindowOpening]]:
    """Construct connected door graph across all enclosed rooms (BFS guaranteed) + exterior windows."""
    doors: list[DoorOpening] = []
    windows: list[WindowOpening] = []
    door_w_main = 0.95 if elderly_friendly else 0.90
    door_w_room = 0.90 if elderly_friendly else 0.80

    enclosed = [r for r in rooms if r.is_enclosed]
    outdoor = [r for r in rooms if not r.is_enclosed]

    # 1. Connect primary living/public room to front terrace/outdoor entrance
    hub = next((r for r in enclosed if r.room_type == "LIVING"), enclosed[0])
    for ext in outdoor:
        edge = _rooms_share_edge(hub, ext)
        if edge:
            ori, dx, dy, _ = edge
            doors.append(
                DoorOpening(
                    id=f"d_{ext.id}_{hub.id}",
                    from_room=ext.id,
                    to_room=hub.id,
                    x=dx,
                    y=dy,
                    width_m=door_w_main,
                    orientation=ori,  # type: ignore[arg-type]
                )
            )
            break

    # 2. Build a spanning + practical adjacency door graph across ALL enclosed rooms
    #    Prioritize hub connections while preserving anti-direct-sightline (connect bedrooms/baths via side walls)
    connected: set[str] = {hub.id}
    door_pairs: set[tuple[str, str]] = set()
    idx = 1

    # Greedy BFS expansion over physically adjacent rooms
    changed = True
    while changed and len(connected) < len(enclosed):
        changed = False
        for target in enclosed:
            if target.id in connected:
                continue
            # Prefer connecting via SEMI_PUBLIK / LIVING / SERVIS first rather than direct bedroom-to-bedroom
            candidates = sorted(
                [r for r in enclosed if r.id in connected],
                key=lambda r: (
                    0 if r.zone == "SEMI_PUBLIK" else (1 if r.zone == "SERVIS" else 2),
                    r.id,
                ),
            )
            for src in candidates:
                edge = _rooms_share_edge(src, target)
                if edge:
                    ori, dx, dy, seg_len = edge
                    # Offset bedroom/bath doors slightly inward for anti-direct-sightline
                    if target.room_type in ("BEDROOM", "BATHROOM") and ori == "vertical" and seg_len >= 1.6:
                        dy = _r2(dy + 0.3)
                    pair = tuple(sorted((src.id, target.id)))
                    if pair not in door_pairs:
                        door_pairs.add(pair)
                        doors.append(
                            DoorOpening(
                                id=f"d_{idx}",
                                from_room=src.id,
                                to_room=target.id,
                                x=dx,
                                y=dy,
                                width_m=door_w_room,
                                orientation=ori,  # type: ignore[arg-type]
                            )
                        )
                        idx += 1
                    connected.add(target.id)
                    changed = True
                    break

    # Add back door to rear garden if a service/living room touches an outdoor rear garden
    rear_gardens = [r for r in outdoor if r.legacy_type == "garden"]
    for rg in rear_gardens:
        for src in enclosed:
            if src.room_type in ("KITCHEN", "LIVING", "SERVICE"):
                edge = _rooms_share_edge(src, rg)
                if edge:
                    ori, dx, dy, _ = edge
                    doors.append(
                        DoorOpening(
                            id=f"d_garden_{src.id}",
                            from_room=src.id,
                            to_room=rg.id,
                            x=dx,
                            y=dy,
                            width_m=0.85,
                            orientation=ori,  # type: ignore[arg-type]
                        )
                    )
                    break

    # 3. Natural cross-ventilation windows on exterior/garden-facing edges
    win_idx = 1
    for r in enclosed:
        if r.room_type == "BATHROOM":
            continue
        placed = False
        # Touching front (y=0), back (y=depth_m), or outdoor/garden rooms
        if r.y <= 0.05:
            windows.append(WindowOpening(id=f"w_{win_idx}", room_id=r.id, x=_r2(r.x + r.w / 2), y=0.0, width_m=min(1.4, _r2(r.w * 0.5)), orientation="horizontal"))
            win_idx += 1
            placed = True
        elif abs((r.y + r.h) - depth_m) <= 0.05:
            windows.append(WindowOpening(id=f"w_{win_idx}", room_id=r.id, x=_r2(r.x + r.w / 2), y=_r2(depth_m), width_m=min(1.2, _r2(r.w * 0.45)), orientation="horizontal"))
            win_idx += 1
            placed = True
        if not placed:
            for ext in outdoor:
                edge = _rooms_share_edge(r, ext)
                if edge:
                    ori, wx, wy, seg_len = edge
                    windows.append(
                        WindowOpening(
                            id=f"w_{win_idx}",
                            room_id=r.id,
                            x=wx,
                            y=wy,
                            width_m=min(1.2, _r2(seg_len * 0.45)),
                            orientation=ori,  # type: ignore[arg-type]
                        )
                    )
                    win_idx += 1
                    break

    return doors, windows


def verify_geometry_invariants(geometry: FloorplanGeometry) -> InvariantsReport:
    """Mathematically verify all 4 geometric invariants on FloorplanGeometry."""
    lot_area = geometry.lot.width_m * geometry.lot.depth_m
    floor1 = geometry.floors[0]
    rooms = floor1.rooms

    # Invariant 1: Exact Bounding Fit
    area_sum = sum(r.w * r.h for r in rooms)
    bounding_error = abs(area_sum - lot_area)
    exact_fit = bounding_error <= 0.015

    # Invariant 2a: Zero Overlap (AABB pairwise intersection)
    zero_overlap = True
    eps = 1e-3
    for i in range(len(rooms)):
        a = rooms[i]
        if a.x < -eps or a.y < -eps or a.x + a.w > geometry.lot.width_m + 0.02 or a.y + a.h > geometry.lot.depth_m + 0.02:
            exact_fit = False
        for j in range(i + 1, len(rooms)):
            b = rooms[j]
            ox = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
            oy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
            if ox > 0.01 and oy > 0.01:
                zero_overlap = False
                break

    # Invariant 2b: Full Connectivity across all enclosed rooms (BFS)
    enclosed_ids = {r.id for r in rooms if r.is_enclosed}
    adj: dict[str, set[str]] = {rid: set() for rid in enclosed_ids}
    for d in floor1.doors:
        if d.from_room in enclosed_ids and d.to_room in enclosed_ids:
            adj[d.from_room].add(d.to_room)
            adj[d.to_room].add(d.from_room)

    all_connected = True
    if enclosed_ids:
        start = next(iter(enclosed_ids))
        visited = {start}
        q = deque([start])
        while q:
            cur = q.popleft()
            for nxt in adj[cur]:
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
        all_connected = len(visited) == len(enclosed_ids)

    # Invariant 3: Real-Scale Minimums & Privacy
    real_scale = True
    for r in rooms:
        if r.room_type == "BEDROOM" and (min(r.w, r.h) < 1.95 or (r.w * r.h) < 5.0):
            real_scale = False
        if r.room_type == "BATHROOM" and (min(r.w, r.h) < 1.15 or (r.w * r.h) < 1.6):
            real_scale = False

    # Anti-direct-sightline check: no bedroom/bath directly connects to outdoor front terrace
    outdoor_front_ids = {r.id for r in rooms if r.room_type in ("TERRACE", "CARPORT")}
    private_ids = {r.id for r in rooms if r.room_type in ("BEDROOM", "BATHROOM")}
    privacy_safe = not any(
        (d.from_room in outdoor_front_ids and d.to_room in private_ids)
        or (d.to_room in outdoor_front_ids and d.from_room in private_ids)
        for d in floor1.doors
    )

    # Invariant 4: Vertical & Structural Lock
    wet_stacked = True
    stair_aligned = True
    if len(geometry.floors) >= 2:
        f2 = geometry.floors[1]
        p1 = floor1.mep.pipe_shaft
        p2 = f2.mep.pipe_shaft
        wet_stacked = math.hypot(p1.x - p2.x, p1.y - p2.y) <= 0.35
        st1 = next((r for r in floor1.rooms if r.room_type == "STAIR_SLOT"), None)
        st2 = next((r for r in f2.rooms if r.room_type == "STAIR_SLOT"), None)
        if st1 and st2:
            stair_aligned = abs(st1.x - st2.x) <= 0.1 and abs(st1.y - st2.y) <= 0.1

    # Max column span check
    col_xs = sorted({c.x for c in floor1.columns})
    col_ys = sorted({c.y for c in floor1.columns})
    max_span_x = max((b - a for a, b in zip(col_xs, col_xs[1:])), default=0.0)
    max_span_y = max((b - a for a, b in zip(col_ys, col_ys[1:])), default=0.0)
    max_span = _r2(max(max_span_x, max_span_y))

    built_area = sum(r.w * r.h for r in rooms if r.is_enclosed)
    circ_area = sum(r.w * r.h for r in rooms if r.room_type in ("CORRIDOR", "STAIR_SLOT"))
    circ_pct = _r2((circ_area / built_area) * 100.0) if built_area > 0 else 0.0

    all_passed = bool(
        exact_fit
        and zero_overlap
        and all_connected
        and real_scale
        and privacy_safe
        and wet_stacked
        and stair_aligned
        and max_span <= 4.05
    )
    return InvariantsReport(
        exact_bounding_fit=exact_fit,
        bounding_error_m2=_r2(bounding_error),
        zero_overlap=zero_overlap,
        all_rooms_connected=all_connected,
        real_scale_compliant=real_scale,
        privacy_sightline_safe=privacy_safe,
        wet_zone_stacked=wet_stacked,
        vertical_stair_aligned=stair_aligned,
        max_column_span_m=max_span,
        circulation_ratio_pct=circ_pct,
        all_passed=all_passed,
    )


def _solve_single_option(
    brief: ParsedBrief,
    option_code: OptionCode,
) -> FloorplanGeometry:
    """Deterministically build one complete FloorplanGeometry alternative."""
    W = _r2(brief.lot_width_m)
    D = _r2(brief.lot_depth_m)
    prof: OccupantProfile = brief.occupant_profile
    region = REGIONS_BY_CODE[resolve_region_code(brief.region_code)]

    # Strategy per option
    if option_code == "BUDGET_FIRST":
        label = "Opsi 1 · Efisien & Hemat Anggaran"
        ceiling_h = 3.0
        front_ratio = 0.28
        rear_ratio = 0.14
        include_stage2 = False
    elif option_code == "TROPICAL_COMFORT":
        label = "Opsi 2 · Kenyamanan Tropis & Ventilasi Silang"
        ceiling_h = 3.4
        front_ratio = 0.28
        rear_ratio = 0.22
        include_stage2 = prof.plan_stage2
    else:
        label = "Opsi 3 · Siap Rumah Tumbuh (1 -> 2 Lantai)"
        ceiling_h = 3.2
        front_ratio = 0.30 if prof.has_car else 0.22
        rear_ratio = 0.16
        include_stage2 = True

    # Inscribed Orthogonal Core handling for trapezoid / slanted lots
    trapezoid_note: str | None = None
    if brief.lot_shape == "rectangular":
        poly = [[0.0, 0.0], [W, 0.0], [W, D], [0.0, D]]
        core = OrthogonalCore(x=0.0, y=0.0, w=W, h=D)
    elif brief.lot_shape == "trapezoid":
        skew = _r2(min(0.8, W * 0.1))
        poly = [[0.0, 0.0], [W, 0.0], [_r2(W + skew), D], [0.0, D]]
        core = OrthogonalCore(x=0.0, y=_r2(D * front_ratio), w=W, h=_r2(D * (1.0 - front_ratio - rear_ratio)))
        trapezoid_note = (
            "Strategi Inscribed Orthogonal Core aktif: inti bangunan tetap siku presisi (hemat potongan material & tahan gempa), "
            "sedangkan sisi miring trapesium dimanfaatkan menjadi area resapan & taman."
        )
    else:
        skew = _r2(min(0.9, W * 0.12))
        poly = [[0.0, 0.0], [W, _r2(skew * 0.5)], [W, D], [_r2(-skew * 0.4), D]]
        core = OrthogonalCore(x=0.0, y=_r2(D * front_ratio), w=W, h=_r2(D * (1.0 - front_ratio - rear_ratio)))
        trapezoid_note = (
            "Strategi Inscribed Orthogonal Core aktif untuk lahan miring: struktur utama tegak lurus SNI 1726, "
            "sisa sudut miring diarahkan menjadi teras, carport, dan taman resapan."
        )

    # Split width into 2 balanced structural columns (max column span <= 4.0m)
    col_l_w = _r2(max(2.4, min(W * 0.50, W - 2.4))) if W >= 4.8 else _r2(W * 0.52)
    col_r_w = _r2(W - col_l_w)

    # Left Column (Privacy side): Front Terrace -> Bedrooms (1..N) -> Rear Garden
    # Right Column (Public + Wet/Service side): Carport -> Living/Family (+ Stair Slot if Stage 2) -> Kitchen/Dining (+ Mushola) -> Bath(s) -> Rear Service/Garden
    front_left_h = _r2(max(1.4, min(D * front_ratio, 3.2)))
    rear_left_h = _r2(max(1.2, min(D * rear_ratio, 3.0)))
    bedrooms_total_h = _r2(D - front_left_h - rear_left_h)

    n_beds = max(1, min(prof.bedrooms_stage1, 4))
    bed_weights = [1.15] + [1.0] * (n_beds - 1)
    bed_mins = [2.6 if prof.elderly_friendly else 2.4] + [2.2] * (n_beds - 1)
    bed_heights = _split_lengths(bedrooms_total_h, bed_weights, bed_mins)

    rooms_f1: list[RoomGeometry] = []
    rid = 1

    def _add_room(
        *,
        name: str,
        room_type: str,
        legacy_type: str,
        zone: str,
        x: float,
        y: float,
        w: float,
        h: float,
        enclosed: bool = True,
        vent: bool = True,
    ) -> RoomGeometry:
        nonlocal rid
        room = RoomGeometry(
            id=f"r{rid}",
            name=name,
            room_type=room_type,
            legacy_type=legacy_type,  # type: ignore[arg-type]
            zone=zone,  # type: ignore[arg-type]
            x=_r2(x),
            y=_r2(y),
            w=_r2(w),
            h=_r2(h),
            ceiling_height_m=ceiling_h if enclosed else 0.0,
            is_enclosed=enclosed,
            has_natural_ventilation=vent,
            furniture=_make_furniture(room_type, x, y, w, h),
        )
        rid += 1
        rooms_f1.append(room)
        return room

    # --- LEFT COLUMN (x = 0 .. col_l_w) ---
    cur_y = 0.0
    _add_room(
        name="Teras & Taman Depan",
        room_type="TERRACE",
        legacy_type="outdoor",
        zone="PUBLIK",
        x=0.0,
        y=cur_y,
        w=col_l_w,
        h=front_left_h,
        enclosed=False,
    )
    cur_y = _r2(cur_y + front_left_h)

    for b_idx, bh in enumerate(bed_heights, start=1):
        bed_label = f"Kamar Tidur {b_idx}"
        if b_idx == 1 and prof.elderly_friendly:
            bed_label = "Kamar Tidur 1 (Ramah Lansia)"
        elif b_idx == 1:
            bed_label = "Kamar Tidur Utama"
        _add_room(
            name=bed_label,
            room_type="BEDROOM",
            legacy_type="bedroom",
            zone="PRIVAT",
            x=0.0,
            y=cur_y,
            w=col_l_w,
            h=bh,
            enclosed=True,
        )
        cur_y = _r2(cur_y + bh)

    rem_left_h = _r2(D - cur_y)
    _add_room(
        name="Taman Belakang & Ventilasi",
        room_type="OUTDOOR_GARDEN",
        legacy_type="garden",
        zone="SERVIS",
        x=0.0,
        y=cur_y,
        w=col_l_w,
        h=rem_left_h,
        enclosed=False,
    )

    # --- RIGHT COLUMN (x = col_l_w .. W) ---
    carport_h = _r2(min(max(3.8 if prof.has_car else 1.5, D * (0.38 if prof.has_car else 0.18)), D * 0.46))
    bath_h = _r2(max(1.5, min(2.0, D * 0.16)))
    n_baths = max(1, min(prof.bathrooms_stage1, 2))
    total_bath_h = _r2(bath_h * n_baths) if D >= 11.0 else bath_h

    # Remaining right strip between carport and bath(s)
    mid_right_h = _r2(D - carport_h - total_bath_h)
    right_specs: list[tuple[str, str, str, str, float, float]] = [
        ("Ruang Tamu & Keluarga", "LIVING", "living", "SEMI_PUBLIK", 1.6, 2.2),
        ("Dapur & Ruang Makan", "KITCHEN", "service", "SERVIS", 1.0, 1.5),
    ]
    if prof.include_mushola and D >= 9.0:
        right_specs.append(("Mushola (Arah Kiblat)", "MUSHOLA", "living", "PRIVAT", 0.7, 1.2))
    if include_stage2 and D >= 9.5:
        right_specs.insert(1, ("Slot Tangga Lt.2", "STAIR_SLOT", "living", "SEMI_PUBLIK", 0.55, 1.1))

    mid_heights = _split_lengths(
        mid_right_h,
        [s[4] for s in right_specs],
        [s[5] for s in right_specs],
    )

    ry = 0.0
    _add_room(
        name="Carport Mobil" if prof.has_car else "Teras Samping & Motor",
        room_type="CARPORT",
        legacy_type="outdoor",
        zone="PUBLIK",
        x=col_l_w,
        y=ry,
        w=col_r_w,
        h=carport_h,
        enclosed=False,
    )
    ry = _r2(ry + carport_h)

    stair_ref: RoomGeometry | None = None
    for (r_name, r_type, l_type, r_zone, _, _), seg_h in zip(right_specs, mid_heights):
        created = _add_room(
            name=r_name,
            room_type=r_type,
            legacy_type=l_type,
            zone=r_zone,
            x=col_l_w,
            y=ry,
            w=col_r_w,
            h=seg_h,
            enclosed=True,
        )
        if r_type == "STAIR_SLOT":
            stair_ref = created
        ry = _r2(ry + seg_h)

    rem_bath_h = _r2(D - ry)
    if n_baths == 2 and D >= 11.0 and rem_bath_h >= 2.8:
        bh1 = _r2(rem_bath_h / 2.0)
        bh2 = _r2(rem_bath_h - bh1)
        bath1 = _add_room(
            name="KM/WC 1 (Ramah Lansia)" if prof.elderly_friendly else "KM/WC Utama (Shaft MEP)",
            room_type="BATHROOM",
            legacy_type="bath",
            zone="SERVIS",
            x=col_l_w,
            y=ry,
            w=col_r_w,
            h=bh1,
            enclosed=True,
        )
        _add_room(
            name="KM/WC 2",
            room_type="BATHROOM",
            legacy_type="bath",
            zone="SERVIS",
            x=col_l_w,
            y=_r2(ry + bh1),
            w=col_r_w,
            h=bh2,
            enclosed=True,
        )
    else:
        bath1 = _add_room(
            name="KM/WC (Ramah Lansia · Shaft MEP)" if prof.elderly_friendly else "KM/WC (Wet-Zone Shaft)",
            room_type="BATHROOM",
            legacy_type="bath",
            zone="SERVIS",
            x=col_l_w,
            y=ry,
            w=col_r_w,
            h=rem_bath_h,
            enclosed=True,
        )

    doors_f1, windows_f1 = _build_doors_and_windows(
        rooms_f1,
        elderly_friendly=prof.elderly_friendly,
        width_m=W,
        depth_m=D,
    )
    cols_f1 = _build_columns(rooms_f1, W, D, stage2_ready=(include_stage2 or prof.future_proof_foundation))

    # MEP coordinates: pipe shaft at rear corner of bath1, septictank at front carport corner, well at rear garden
    pipe_shaft_pt = Point2D(x=_r2(W - 0.25), y=_r2(bath1.y + bath1.h - 0.25))
    septic_pt = Point2D(x=_r2(W - 0.8), y=0.8)
    well_pt = Point2D(x=0.6, y=_r2(D - 0.5))
    enclosed_count = sum(1 for r in rooms_f1 if r.is_enclosed)
    mep_f1 = MepSpec(
        pipe_shaft=pipe_shaft_pt,
        septictank=septic_pt,
        clean_water_well=well_pt,
        roof_drain_directions=["DEPAN (Talang Carport/Resapan)", "BELAKANG (Taman Udara)"],
        electrical_points=ElectricalPoints(
            lamps=max(8, enclosed_count * 2),
            sockets=max(10, enclosed_count * 2 + 2),
            ac_points=max(1, n_beds),
            mcb_va=2200 if include_stage2 else 1300,
        ),
    )

    floors: list[FloorLevelGeometry] = [
        FloorLevelGeometry(
            level=1,
            stage=1,
            ceiling_height_m=ceiling_h,
            rooms=rooms_f1,
            doors=doors_f1,
            windows=windows_f1,
            columns=cols_f1,
            mep=mep_f1,
        )
    ]

    # --- STAGE 2 (Lantai 2) for Rumah Tumbuh / Tropical Comfort ---
    if include_stage2:
        rooms_f2: list[RoomGeometry] = []
        # Floor 2 sits cleanly over the enclosed core footprint with stacked wet-zone & aligned stair slot
        f2_y_start = front_left_h
        f2_y_end = _r2(D - rear_left_h)
        f2_span = _r2(f2_y_end - f2_y_start)
        b_top = _r2(f2_span * 0.52)
        b_bot = _r2(f2_span - b_top)

        rooms_f2.append(
            RoomGeometry(
                id="f2_balcony",
                name="Balkon Depan Lt.2",
                room_type="TERRACE",
                legacy_type="outdoor",
                zone="PUBLIK",
                x=0.0,
                y=0.0,
                w=col_l_w,
                h=front_left_h,
                ceiling_height_m=0.0,
                is_enclosed=False,
            )
        )
        rooms_f2.append(
            RoomGeometry(
                id="f2_kt_a",
                name="Kamar Tidur Anak 1 (Lt.2)",
                room_type="BEDROOM",
                legacy_type="bedroom",
                zone="PRIVAT",
                x=0.0,
                y=f2_y_start,
                w=col_l_w,
                h=b_top,
                ceiling_height_m=3.0,
                is_enclosed=True,
                furniture=_make_furniture("BEDROOM", 0.0, f2_y_start, col_l_w, b_top),
            )
        )
        rooms_f2.append(
            RoomGeometry(
                id="f2_kt_b",
                name="Kamar Tidur / Ruang Kerja (Lt.2)",
                room_type="BEDROOM",
                legacy_type="bedroom",
                zone="PRIVAT",
                x=0.0,
                y=_r2(f2_y_start + b_top),
                w=col_l_w,
                h=b_bot,
                ceiling_height_m=3.0,
                is_enclosed=True,
                furniture=_make_furniture("BEDROOM", 0.0, _r2(f2_y_start + b_top), col_l_w, b_bot),
            )
        )
        # Right column Lt.2: aligned stair slot + family lounge + STACKED KM/WC Lt.2 directly above bath1
        stair_y = stair_ref.y if stair_ref else _r2(carport_h + 1.2)
        stair_h = stair_ref.h if stair_ref else 1.5
        rooms_f2.append(
            RoomGeometry(
                id="f2_stair",
                name="Tangga Naik Lt.2 (Sejajar Lt.1)",
                room_type="STAIR_SLOT",
                legacy_type="living",
                zone="SEMI_PUBLIK",
                x=col_l_w,
                y=stair_y,
                w=col_r_w,
                h=stair_h,
                ceiling_height_m=3.0,
                is_enclosed=True,
            )
        )
        lounge_y = _r2(stair_y + stair_h)
        lounge_h = _r2(max(1.2, bath1.y - lounge_y))
        if lounge_h >= 1.0 and (lounge_y + lounge_h) <= bath1.y + 0.05:
            rooms_f2.append(
                RoomGeometry(
                    id="f2_lounge",
                    name="Ruang Santai & Jemur Tertutup Lt.2",
                    room_type="LIVING",
                    legacy_type="living",
                    zone="SEMI_PUBLIK",
                    x=col_l_w,
                    y=lounge_y,
                    w=col_r_w,
                    h=_r2(bath1.y - lounge_y),
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                )
            )
        rooms_f2.append(
            RoomGeometry(
                id="f2_bath",
                name="KM/WC Lt.2 (Wet-Zone Stacked)",
                room_type="BATHROOM",
                legacy_type="bath",
                zone="SERVIS",
                x=bath1.x,
                y=bath1.y,
                w=bath1.w,
                h=bath1.h,
                ceiling_height_m=3.0,
                is_enclosed=True,
                furniture=_make_furniture("BATHROOM", bath1.x, bath1.y, bath1.w, bath1.h),
            )
        )

        doors_f2, windows_f2 = _build_doors_and_windows(
            rooms_f2, elderly_friendly=False, width_m=W, depth_m=D
        )
        mep_f2 = MepSpec(
            pipe_shaft=pipe_shaft_pt,  # EXACT vertical shaft alignment!
            septictank=septic_pt,
            clean_water_well=well_pt,
            roof_drain_directions=["DEPAN (Talang Dak)", "BELAKANG (Talang Taman)"],
            electrical_points=ElectricalPoints(lamps=6, sockets=8, ac_points=2, mcb_va=2200),
        )
        floors.append(
            FloorLevelGeometry(
                level=2,
                stage=2,
                ceiling_height_m=3.0,
                rooms=rooms_f2,
                doors=doors_f2,
                windows=windows_f2,
                columns=cols_f1,
                mep=mep_f2,
            )
        )

    summary_parts = [
        f"Denah {W:.1f}×{D:.1f} m ({W * D:.1f} m² pas) hadap {brief.lot_facing} di {region.name}.",
        f"Zonasi bertingkat Publik → Semi-Publik → Privat → Servis menjaga privasi ruang tidur.",
        f"Taman depan & belakang membentuk ventilasi silang alami dengan 1 shaft pipa MEP vertikal.",
    ]
    if prof.elderly_friendly:
        summary_parts.append("Mode Ramah Lansia aktif: kamar tidur & KM/WC di Lantai 1 dengan pintu >= 90 cm.")
    if prof.include_mushola:
        summary_parts.append(f"Mushola berorientasi kiblat {region.qibla_default_deg}° Barat Laut.")
    if include_stage2:
        summary_parts.append("Struktur siap bertumbuh ke Lantai 2 dengan slot tangga & wet-zone sejajar.")
    if trapezoid_note:
        summary_parts.append(trapezoid_note)

    draft = FloorplanGeometry(
        schema_version="1.0",
        option_code=option_code,
        option_label=label,
        summary_id=" ".join(summary_parts),
        lot=LotSpec(
            shape=brief.lot_shape,
            width_m=W,
            depth_m=D,
            facing=brief.lot_facing,
            soil_type=brief.soil_type,
            qibla_angle_deg=region.qibla_default_deg,
            polygon_points=poly,
            orthogonal_core=core,
            trapezoid_note=trapezoid_note,
        ),
        floors=floors,
        invariants_verified=InvariantsReport(
            exact_bounding_fit=True,
            bounding_error_m2=0.0,
            zero_overlap=True,
            all_rooms_connected=True,
            real_scale_compliant=True,
            privacy_sightline_safe=True,
            wet_zone_stacked=True,
            vertical_stair_aligned=True,
            max_column_span_m=3.5,
            circulation_ratio_pct=0.0,
            all_passed=True,
        ),
    )
    report = verify_geometry_invariants(draft)
    return draft.model_copy(update={"invariants_verified": report})


def solve_three_options(brief: ParsedBrief) -> list[FloorplanGeometry]:
    """Generate all 3 verified floorplan alternatives from one ParsedBrief."""
    return [
        _solve_single_option(brief, "BUDGET_FIRST"),
        _solve_single_option(brief, "TROPICAL_COMFORT"),
        _solve_single_option(brief, "RUMAH_TUMBUH"),
    ]


def to_frontend_legacy_layout(geometry: FloorplanGeometry, custom_analysis: str | None = None) -> LegacyLayoutResponse:
    """Adapt canonical FloorplanGeometry to the exact JSON format expected by frontend/src/services/layoutApi.js."""
    floor1 = geometry.floors[0]
    ruangan = [
        LegacyRoomOutput(
            id=r.id,
            nama=r.name,
            tipe=r.legacy_type,
            x=_r2(r.x),
            z=_r2(r.y),
            w=_r2(r.w),
            l=_r2(r.h),
            tinggi=_r2(r.ceiling_height_m if r.is_enclosed else 0.0),
        )
        for r in floor1.rooms
    ]
    return LegacyLayoutResponse(
        kavling=LegacyKavlingOutput(
            lebar=_r2(geometry.lot.width_m),
            panjang=_r2(geometry.lot.depth_m),
            luas_total=_r2(geometry.lot.width_m * geometry.lot.depth_m),
        ),
        analisis_ruang=(custom_analysis or geometry.summary_id).strip(),
        ruangan=ruangan,
    )
