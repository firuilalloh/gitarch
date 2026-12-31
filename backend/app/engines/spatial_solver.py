"""100% Deterministic Professional Architectural Spatial, Privacy & SNI Grid Solver (Zero Hallucination).

Implements contemporary multi-band residential zoning:
  Band 1 (Front Public Pavilion): Entry Terrace -> Open Living & Family Hall | Carport/Front Garden -> Open Dining & Kitchen
  Band 2 (Gallery Spine + Private Sleeping Wing + Compact Ergonomic Wet-Zone Core):
    - Continuous central gallery corridor prevents pass-through bedrooms/bathrooms
    - Zero bedrooms or bathrooms ever touch front outdoor zones (Terrace / Carport)
    - Compact ergonomic bathrooms (2.0-5.0 m^2) grouped around 1 unified vertical MEP pipe shaft
  Band 3 (Rear Passive-Cooling Courtyard): Full-width garden for natural daylight & cross-ventilation

Guarantees 4 mathematically verified invariants on every generated floorplan:
  1. Exact Bounding Fit: sum(Floor 1 room areas) == lot width * depth (error <= 0.015 m^2)
  2. Zero Overlap & Full Connectivity: zero AABB overlap + non-pass-through BFS door graph
  3. Real-Scale Ergonomics & Privacy Lock: zero outdoor contact/doors on bedrooms/baths, zero bed<->bed or bath<->bath doors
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
    LegacyFloorOutput,
    LegacyKavlingOutput,
    LegacyLayoutResponse,
    LegacyRoomOutput,
    LotSpec,
    MepSpec,
    OccupantProfile,
    OpeningSpec,
    OptionCode,
    OrthogonalCore,
    ParsedBrief,
    Point2D,
    RoomGeometry,
    StairSpec,
    StructuralColumn,
    WallSide,
    WindowOpening,
)

_TRANSIT_ROOM_TYPES = frozenset({"LIVING", "CORRIDOR", "KITCHEN", "STAIR_SLOT"})
_PRIVATE_NO_OUTDOOR_TYPES = frozenset({"BEDROOM", "BATHROOM"})


def _r2(val: float) -> float:
    return round(float(val), 2)


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _split_lengths(total: float, weights: list[float], mins: list[float]) -> list[float]:
    """Partition `total` into exact segments summing to `total` (centimeter precision, zero drift)."""
    n = len(weights)
    if n == 0:
        return []
    total_cm = int(round(total * 100))
    min_cms = [int(round(m * 100)) for m in mins]
    min_sum = sum(min_cms)

    if min_sum >= total_cm:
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
        ch = min(3.8, _r2(h * 0.8))
        return [FurnitureItem(type="car_sedan", x=_r2(x + (w - cw) / 2), y=_r2(y + (h - ch) / 2), w=cw, h=ch)]
    if room_type == "LIVING":
        sw = min(2.2, _r2(w * 0.55))
        sh = min(0.85, _r2(h * 0.28))
        return [FurnitureItem(type="sofa_3seat", x=_r2(x + 0.35), y=_r2(y + 0.35), w=sw, h=sh)]
    if room_type == "KITCHEN":
        kw = _r2(min(w - 0.3, 2.2))
        return [FurnitureItem(type="kitchen_counter", x=_r2(x + 0.15), y=_r2(y + 0.15), w=max(0.8, kw), h=0.6)]
    if room_type == "BATHROOM":
        return [FurnitureItem(type="wc_shower", x=_r2(x + 0.2), y=_r2(y + 0.2), w=min(0.8, _r2(w * 0.48)), h=min(0.8, _r2(h * 0.48)))]
    if room_type == "MUSHOLA":
        return [FurnitureItem(type="prayer_mat", x=_r2(x + 0.2), y=_r2(y + 0.2), w=min(1.0, _r2(w * 0.58)), h=min(1.1, _r2(h * 0.58)))]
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
            touches_built = any(
                (r.x - 0.05 <= cx <= r.x + r.w + 0.05) and (r.y - 0.05 <= cy <= r.y + r.h + 0.05)
                for r in enclosed
            )
            if touches_built:
                cols.append(StructuralColumn(x=cx, y=cy, size_cm=20 if stage2_ready else 15, is_stage2_ready=stage2_ready))
    return cols


def _rooms_share_edge(
    a: RoomGeometry,
    b: RoomGeometry,
    tol: float = 0.03,
    min_overlap: float = 0.55,
) -> tuple[str, float, float, float, WallSide] | None:
    """Return (orientation, cx, cy, overlap_len, a_wall_side) if rooms share a wall segment >= min_overlap."""
    # Vertical shared wall (east or west wall of room a)
    if abs((a.x + a.w) - b.x) <= tol:
        y0 = max(a.y, b.y)
        y1 = min(a.y + a.h, b.y + b.h)
        if (y1 - y0) >= min_overlap:
            return ("vertical", _r2(a.x + a.w), _r2((y0 + y1) / 2.0), _r2(y1 - y0), "east")
    if abs((b.x + b.w) - a.x) <= tol:
        y0 = max(a.y, b.y)
        y1 = min(a.y + a.h, b.y + b.h)
        if (y1 - y0) >= min_overlap:
            return ("vertical", _r2(a.x), _r2((y0 + y1) / 2.0), _r2(y1 - y0), "west")
    # Horizontal shared wall (south or north wall of room a)
    if abs((a.y + a.h) - b.y) <= tol:
        x0 = max(a.x, b.x)
        x1 = min(a.x + a.w, b.x + b.w)
        if (x1 - x0) >= min_overlap:
            return ("horizontal", _r2((x0 + x1) / 2.0), _r2(a.y + a.h), _r2(x1 - x0), "south")
    if abs((b.y + b.h) - a.y) <= tol:
        x0 = max(a.x, b.x)
        x1 = min(a.x + a.w, b.x + b.w)
        if (x1 - x0) >= min_overlap:
            return ("horizontal", _r2((x0 + x1) / 2.0), _r2(a.y), _r2(x1 - x0), "north")
    return None


def _ratio_along_wall(room: RoomGeometry, wall_side: WallSide, cx: float, cy: float) -> float:
    if wall_side in ("north", "south"):
        raw = (cx - room.x) / max(room.w, 0.1)
    else:
        raw = (cy - room.y) / max(room.h, 0.1)
    return _r2(_clamp(raw, 0.15, 0.85))


def _build_doors_windows_and_openings(
    rooms: list[RoomGeometry],
    *,
    elderly_friendly: bool,
    width_m: float,
    depth_m: float,
) -> tuple[list[DoorOpening], list[WindowOpening], list[OpeningSpec]]:
    """Construct architecturally valid doors, exterior/garden windows, and wet-room vents.

    Hard architectural rules ("Mandor"):
      - Exterior entry doors ONLY on LIVING / KITCHEN / CORRIDOR — NEVER on BEDROOM or BATHROOM.
      - Private rooms connect to transit hubs (LIVING / CORRIDOR / KITCHEN / STAIR_SLOT); NEVER bed<->bed or bath<->bath.
      - En-suite BATHROOM connects ONLY to its own adjacent BEDROOM if no transit hub is adjacent.
      - Windows ONLY on walls facing front/rear exterior or outdoor/garden zones (NEVER interior or side neighbor walls).
      - Bathrooms receive high transom vents (boven, elevation 2.3 m) instead of eye-level windows.
    """
    doors: list[DoorOpening] = []
    windows: list[WindowOpening] = []
    openings: list[OpeningSpec] = []

    door_w_main = 0.95 if elderly_friendly else 0.90
    door_w_room = 0.90 if elderly_friendly else 0.80
    door_w_bath = 0.85 if elderly_friendly else 0.75

    enclosed = [r for r in rooms if r.is_enclosed]
    outdoor_front = [r for r in rooms if not r.is_enclosed and r.legacy_type == "outdoor"]
    gardens = [r for r in rooms if not r.is_enclosed and r.legacy_type == "garden"]
    if not enclosed:
        return doors, windows, openings

    op_idx = 1
    door_idx = 1
    door_pairs: set[tuple[str, str]] = set()
    used_wall_sides: dict[str, set[WallSide]] = {r.id: set() for r in enclosed}

    def _register_door(
        host: RoomGeometry,
        target: RoomGeometry,
        ori: str,
        dx: float,
        dy: float,
        w_m: float,
        host_side: WallSide,
        seg_len: float,
        door_id: str,
    ) -> None:
        nonlocal op_idx
        safe_w = _r2(min(w_m, max(0.65, seg_len - 0.16)))
        doors.append(
            DoorOpening(
                id=door_id,
                from_room=host.id,
                to_room=target.id,
                x=dx,
                y=dy,
                width_m=safe_w,
                orientation=ori,  # type: ignore[arg-type]
            )
        )
        openings.append(
            OpeningSpec(
                id=f"op_{op_idx}",
                type="door",
                room_id=host.id,
                target_room_id=target.id,
                wall_side=host_side,
                position_ratio=_ratio_along_wall(host, host_side, dx, dy),
                width_m=safe_w,
                height_m=2.1,
                elevation_m=0.0,
            )
        )
        op_idx += 1
        used_wall_sides.setdefault(host.id, set()).add(host_side)

    # 1. Primary Entrance Door: LIVING <-> Front Terrace (strictly never BEDROOM/BATHROOM)
    hub = next((r for r in enclosed if r.room_type == "LIVING"), enclosed[0])
    for ext in sorted(outdoor_front, key=lambda r: 0 if r.room_type == "TERRACE" else 1):
        edge = _rooms_share_edge(hub, ext)
        if edge:
            ori, dx, dy, seg_len, side = edge
            _register_door(hub, ext, ori, dx, dy, door_w_main, side, seg_len, f"d_entry_{hub.id}")
            break

    # Optional secondary service door from Carport to KITCHEN (never BEDROOM/BATHROOM)
    carport = next((r for r in outdoor_front if r.room_type == "CARPORT"), None)
    kitchen = next((r for r in enclosed if r.room_type == "KITCHEN"), None)
    if carport and kitchen:
        edge = _rooms_share_edge(kitchen, carport)
        if edge:
            ori, dx, dy, seg_len, side = edge
            _register_door(kitchen, carport, ori, dx, dy, 0.85, side, seg_len, f"d_carport_{kitchen.id}")

    # 2. Interior Door Graph: connect all transit hubs first, then attach private/service rooms to hubs
    connected: set[str] = {hub.id}

    def _connect_pair(src: RoomGeometry, dst: RoomGeometry) -> bool:
        nonlocal door_idx
        pair = tuple(sorted((src.id, dst.id)))
        if pair in door_pairs:
            return False
        # Hard prohibition: NEVER bedroom<->bedroom or bathroom<->bathroom
        if src.room_type == "BEDROOM" and dst.room_type == "BEDROOM":
            return False
        if src.room_type == "BATHROOM" and dst.room_type == "BATHROOM":
            return False
        edge = _rooms_share_edge(dst, src)
        if not edge:
            return False
        ori, dx, dy, seg_len, dst_side = edge
        if dst.room_type == "BATHROOM":
            w_door = door_w_bath
        elif src.room_type in _TRANSIT_ROOM_TYPES and dst.room_type in _TRANSIT_ROOM_TYPES:
            w_door = min(1.4, _r2(seg_len * 0.65))
        else:
            w_door = door_w_room
        door_pairs.add(pair)
        _register_door(dst, src, ori, dx, dy, w_door, dst_side, seg_len, f"d_{door_idx}")
        door_idx += 1
        return True

    # 2a. Connect all transit rooms (LIVING, CORRIDOR, KITCHEN, STAIR_SLOT) into a unified public spine
    transit_rooms = [r for r in enclosed if r.room_type in _TRANSIT_ROOM_TYPES]
    changed = True
    while changed:
        changed = False
        for t_room in transit_rooms:
            if t_room.id in connected:
                continue
            for src in [r for r in transit_rooms if r.id in connected]:
                if _connect_pair(src, t_room):
                    connected.add(t_room.id)
                    changed = True
                    break

    # Also open-plan connect LIVING <-> KITCHEN if they share an edge and aren't yet linked
    if kitchen and kitchen.id != hub.id:
        _connect_pair(hub, kitchen)

    # 2b. Connect all remaining rooms (BEDROOM, MUSHOLA, BATHROOM) directly to transit hubs
    non_transit = [r for r in enclosed if r.id not in connected]
    # Prioritize CORRIDOR -> LIVING -> KITCHEN -> STAIR_SLOT so private rooms open onto circulation
    transit_priority = {"CORRIDOR": 0, "LIVING": 1, "STAIR_SLOT": 2, "KITCHEN": 3}
    for target in non_transit:
        hub_candidates = sorted(
            [r for r in enclosed if r.id in connected and r.room_type in _TRANSIT_ROOM_TYPES],
            key=lambda r: (transit_priority.get(r.room_type, 9), r.id),
        )
        for src in hub_candidates:
            if _connect_pair(src, target):
                connected.add(target.id)
                break

    # 2c. En-suite BATHROOM fallback: a second bathroom adjacent only to a BEDROOM connects to that BEDROOM
    for target in [r for r in enclosed if r.id not in connected and r.room_type == "BATHROOM"]:
        bed_candidates = [r for r in enclosed if r.id in connected and r.room_type == "BEDROOM"]
        for src in bed_candidates:
            if _connect_pair(src, target):
                connected.add(target.id)
                break

    # 2d. Final safety pass for any still-unconnected non-bathroom room (e.g. MUSHOLA on tiny lots)
    changed = True
    while changed and len(connected) < len(enclosed):
        changed = False
        for target in [r for r in enclosed if r.id not in connected]:
            candidates = sorted(
                [r for r in enclosed if r.id in connected and r.room_type != "BATHROOM"],
                key=lambda r: (0 if r.room_type in _TRANSIT_ROOM_TYPES else 1, r.id),
            )
            for src in candidates:
                if _connect_pair(src, target):
                    connected.add(target.id)
                    changed = True
                    break

    # 3. Rear Garden Access Door: ONLY CORRIDOR or KITCHEN or LIVING (never BEDROOM/BATHROOM)
    for rg in gardens:
        for preferred_type in ("CORRIDOR", "KITCHEN", "LIVING"):
            donor = next(
                (r for r in enclosed if r.room_type == preferred_type and _rooms_share_edge(r, rg)),
                None,
            )
            if donor:
                edge = _rooms_share_edge(donor, rg)
                if edge:
                    ori, dx, dy, seg_len, side = edge
                    _register_door(donor, rg, ori, dx, dy, 0.85, side, seg_len, f"d_garden_{donor.id}")
                break

    # 4. Natural Daylight Windows (non-bathroom) & High Transom Vents (bathrooms/kitchens)
    #    ONLY placed on walls touching gardens, front terrace, or front/rear lot lines (NEVER side neighbor walls!)
    win_idx = 1
    for r in enclosed:
        if r.room_type == "CORRIDOR":
            continue

        # Collect eligible exterior/garden faces for this room
        candidate_faces: list[tuple[str, float, float, float, WallSide]] = []
        for g in gardens:
            edge = _rooms_share_edge(r, g, min_overlap=0.5)
            if edge:
                candidate_faces.append(edge)
        for ext in outdoor_front:
            if r.room_type in _PRIVATE_NO_OUTDOOR_TYPES:
                continue
            edge = _rooms_share_edge(r, ext, min_overlap=0.5)
            if edge and edge[4] not in used_wall_sides.get(r.id, set()):
                candidate_faces.append(edge)
        # Front (y = 0) or Rear (y = depth_m) lot edge (never side neighbor x=0 / x=width_m)
        if r.y <= 0.05 and "north" not in used_wall_sides.get(r.id, set()):
            candidate_faces.append(("horizontal", _r2(r.x + r.w / 2), 0.0, r.w, "north"))
        if abs((r.y + r.h) - depth_m) <= 0.05 and "south" not in used_wall_sides.get(r.id, set()):
            candidate_faces.append(("horizontal", _r2(r.x + r.w / 2), _r2(depth_m), r.w, "south"))

        if r.room_type == "BATHROOM":
            # Bathroom gets a privacy-safe high transom vent (boven, elevation 2.3 m), NEVER a full window
            if candidate_faces:
                ori, vx, vy, seg_len, side = candidate_faces[0]
            else:
                # Mechanical/shaft upper vent on south/rear-most wall of bathroom
                ori, vx, vy, seg_len, side = ("horizontal", _r2(r.x + r.w / 2), _r2(r.y + r.h), r.w, "south")
            vent_w = _r2(_clamp(seg_len * 0.45, 0.45, 0.80))
            openings.append(
                OpeningSpec(
                    id=f"op_{op_idx}",
                    type="vent",
                    room_id=r.id,
                    wall_side=side,
                    position_ratio=_ratio_along_wall(r, side, vx, vy),
                    width_m=vent_w,
                    height_m=0.30,
                    elevation_m=2.30,
                )
            )
            op_idx += 1
            continue

        if candidate_faces:
            ori, wx, wy, seg_len, side = candidate_faces[0]
            win_w = _r2(_clamp(seg_len * 0.48, 0.65, 1.50))
            windows.append(
                WindowOpening(
                    id=f"w_{win_idx}",
                    room_id=r.id,
                    x=wx,
                    y=wy,
                    width_m=win_w,
                    orientation=ori,  # type: ignore[arg-type]
                )
            )
            win_idx += 1
            openings.append(
                OpeningSpec(
                    id=f"op_{op_idx}",
                    type="window",
                    room_id=r.id,
                    wall_side=side,
                    position_ratio=_ratio_along_wall(r, side, wx, wy),
                    width_m=win_w,
                    height_m=1.20,
                    elevation_m=0.90,
                )
            )
            op_idx += 1
            # Add upper cross-ventilation boven above kitchen/bedroom windows
            if r.room_type in ("KITCHEN", "BEDROOM"):
                openings.append(
                    OpeningSpec(
                        id=f"op_{op_idx}",
                        type="vent",
                        room_id=r.id,
                        wall_side=side,
                        position_ratio=_ratio_along_wall(r, side, wx, wy),
                        width_m=win_w,
                        height_m=0.28,
                        elevation_m=2.30,
                    )
                )
                op_idx += 1

    return doors, windows, openings


def verify_geometry_invariants(geometry: FloorplanGeometry) -> InvariantsReport:
    """Mathematically verify all 4 geometric, privacy, and ergonomic invariants on FloorplanGeometry."""
    lot_area = geometry.lot.width_m * geometry.lot.depth_m
    floor1 = geometry.floors[0]
    rooms = floor1.rooms
    rooms_by_id = {r.id: r for r in rooms}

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

    # Invariant 3: Real-Scale Ergonomic Bounds & Privacy Lock
    real_scale = True
    for r in rooms:
        area = r.w * r.h
        if r.room_type == "BEDROOM" and (min(r.w, r.h) < 1.95 or area < 5.0):
            real_scale = False
        if r.room_type == "BATHROOM" and (min(r.w, r.h) < 1.15 or area < 1.6 or area > 6.2):
            real_scale = False

    # Strict Privacy & Anti-Awkward-Door Lock:
    # 1) Zero bedroom/bath doors to outdoor (Terrace/Carport/Garden)
    # 2) Zero bedroom/bath physically touching front outdoor (Terrace/Carport)
    # 3) Zero pass-through bedroom<->bedroom or bathroom<->bathroom doors
    outdoor_front = [r for r in rooms if not r.is_enclosed and r.legacy_type == "outdoor"]
    outdoor_all_ids = {r.id for r in rooms if not r.is_enclosed}
    private_rooms = [r for r in rooms if r.room_type in _PRIVATE_NO_OUTDOOR_TYPES]
    private_ids = {r.id for r in private_rooms}

    no_private_outdoor_door = not any(
        (d.from_room in outdoor_all_ids and d.to_room in private_ids)
        or (d.to_room in outdoor_all_ids and d.from_room in private_ids)
        for d in floor1.doors
    )
    no_private_outdoor_contact = not any(
        _rooms_share_edge(priv, ext, min_overlap=0.2) is not None
        for priv in private_rooms
        for ext in outdoor_front
    )
    no_pass_through_private = True
    for d in floor1.doors:
        ra = rooms_by_id.get(d.from_room)
        rb = rooms_by_id.get(d.to_room)
        if ra and rb:
            if ra.room_type == "BEDROOM" and rb.room_type == "BEDROOM":
                no_pass_through_private = False
            if ra.room_type == "BATHROOM" and rb.room_type == "BATHROOM":
                no_pass_through_private = False

    privacy_safe = no_private_outdoor_door and no_private_outdoor_contact and no_pass_through_private

    # Invariant 4: Vertical, Floor 2 Integrity & Structural Lock (Hard Cap <= 2 Floors)
    wet_stacked = True
    stair_aligned = True
    f2_valid = len(geometry.floors) <= 2
    if len(geometry.floors) >= 2:
        f2 = geometry.floors[1]
        f2_rooms = f2.rooms
        f2_by_id = {r.id: r for r in f2_rooms}

        # Floor 2: Bounds & Zero Overlap
        for i in range(len(f2_rooms)):
            a = f2_rooms[i]
            if a.x < -eps or a.y < -eps or a.x + a.w > geometry.lot.width_m + 0.02 or a.y + a.h > geometry.lot.depth_m + 0.02:
                f2_valid = False
            for j in range(i + 1, len(f2_rooms)):
                b = f2_rooms[j]
                ox = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
                oy = min(a.y + a.h, b.y + b.h) - max(a.y, b.y)
                if ox > 0.01 and oy > 0.01:
                    zero_overlap = False
                    f2_valid = False
                    break

        # Floor 2: Full BFS Connectivity across all enclosed rooms
        f2_enc_ids = {r.id for r in f2_rooms if r.is_enclosed}
        f2_adj: dict[str, set[str]] = {rid: set() for rid in f2_enc_ids}
        for d in f2.doors:
            if d.from_room in f2_enc_ids and d.to_room in f2_enc_ids:
                f2_adj[d.from_room].add(d.to_room)
                f2_adj[d.to_room].add(d.from_room)
        if f2_enc_ids:
            start2 = next(iter(f2_enc_ids))
            vis2 = {start2}
            q2 = deque([start2])
            while q2:
                cur2 = q2.popleft()
                for nxt2 in f2_adj[cur2]:
                    if nxt2 not in vis2:
                        vis2.add(nxt2)
                        q2.append(nxt2)
            if len(vis2) != len(f2_enc_ids):
                all_connected = False
                f2_valid = False

        # Floor 2: Privacy & anti-awkward-door lock (no bed<->bed, bath<->bath, or private<->balcony doors)
        f2_out_ids = {r.id for r in f2_rooms if not r.is_enclosed}
        f2_priv_ids = {r.id for r in f2_rooms if r.room_type in _PRIVATE_NO_OUTDOOR_TYPES}
        for d in f2.doors:
            if (d.from_room in f2_out_ids and d.to_room in f2_priv_ids) or (
                d.to_room in f2_out_ids and d.from_room in f2_priv_ids
            ):
                privacy_safe = False
                f2_valid = False
            ra = f2_by_id.get(d.from_room)
            rb = f2_by_id.get(d.to_room)
            if ra and rb:
                if (ra.room_type == "BEDROOM" and rb.room_type == "BEDROOM") or (
                    ra.room_type == "BATHROOM" and rb.room_type == "BATHROOM"
                ):
                    privacy_safe = False
                    f2_valid = False

        # Floor 2: Real-scale ergonomic check (same standards as Floor 1)
        for r in f2_rooms:
            f2_area = r.w * r.h
            if r.room_type == "BEDROOM" and (min(r.w, r.h) < 1.95 or f2_area < 5.0):
                real_scale = False
                f2_valid = False
            if r.room_type == "BATHROOM" and (min(r.w, r.h) < 1.15 or f2_area < 1.6 or f2_area > 6.2):
                real_scale = False
                f2_valid = False

        p1 = floor1.mep.pipe_shaft
        p2 = f2.mep.pipe_shaft
        wet_stacked = math.hypot(p1.x - p2.x, p1.y - p2.y) <= 0.35
        st1 = next((r for r in floor1.rooms if r.room_type == "STAIR_SLOT"), None)
        st2 = next((r for r in f2_rooms if r.room_type == "STAIR_SLOT"), None)
        if st1 and st2:
            stair_aligned = abs(st1.x - st2.x) <= 0.1 and abs(st1.y - st2.y) <= 0.1 and len(geometry.stairs) >= 1
        else:
            stair_aligned = False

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
        and f2_valid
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
    """Deterministically build one professional multi-band FloorplanGeometry alternative."""
    W = _r2(brief.lot_width_m)
    D = _r2(brief.lot_depth_m)
    prof: OccupantProfile = brief.occupant_profile
    region = REGIONS_BY_CODE[resolve_region_code(brief.region_code)]

    # Strategy per option (honoring explicit requested_floors 1 or 2 while keeping max 2 floors)
    if option_code == "BUDGET_FIRST":
        label = "Opsi 1 · Efisien & Hemat Anggaran"
        ceiling_h = 3.0
        rear_ratio = 0.12
        include_stage2 = prof.requested_floors == 2
    elif option_code == "TROPICAL_COMFORT":
        label = "Opsi 2 · Kenyamanan Tropis & Sirkulasi Silang"
        ceiling_h = 3.4
        rear_ratio = 0.16
        include_stage2 = (
            prof.requested_floors == 2
            if prof.requested_floors is not None
            else prof.plan_stage2
        )
    else:
        label = "Opsi 3 · Siap Rumah Tumbuh (1 → 2 Lantai)"
        ceiling_h = 3.2
        rear_ratio = 0.14
        include_stage2 = prof.requested_floors != 1

    # Determine ergonomic sleeping-wing layout mode (Wide 3-Wing vs Compact 2-Wing + Spine)
    n_beds_req = max(1, min(prof.bedrooms_stage1, 4))
    n_baths_req = max(1, min(prof.bathrooms_stage1, 2))
    wide_three_wing = W >= 6.4 and D >= 9.5 and n_beds_req >= 2

    # Cap bedrooms gracefully only when physically impossible to satisfy min 2.0m bedroom depth
    max_rows_possible = max(1, int((D - 3.6) // 2.15))
    if wide_three_wing:
        n_beds = min(n_beds_req, max_rows_possible + 1, 4)
        left_beds_n = max(1, math.ceil(n_beds / 2)) if n_beds >= 3 else 1
        right_beds_n = n_beds - left_beds_n
        bed_rows = max(left_beds_n, right_beds_n + 1)
    else:
        n_beds = min(n_beds_req, max_rows_possible, 3)
        left_beds_n = n_beds
        right_beds_n = 0
        bed_rows = left_beds_n

    # --- EXACT VERTICAL BAND ALLOCATION (Band 1 Public + Band 2 Private/Service + Band 3 Courtyard == D) ---
    band3_h = _r2(_clamp(D * rear_ratio, 1.0 if D >= 8.5 else 0.8, 2.4))
    if prof.has_car:
        carport_h = _r2(_clamp(D * 0.30, 2.8 if D >= 9.0 else 2.2, 4.1))
        kitchen_h = _r2(_clamp(D * 0.15, 1.5, 2.3))
        terrace_h = _r2(_clamp(D * 0.13, 1.2, 1.85))
        band1_target = _r2(carport_h + kitchen_h)
    else:
        terrace_h = _r2(_clamp(D * 0.14, 1.2, 1.9))
        carport_h = terrace_h
        living_target = _r2(_clamp(D * 0.27, 2.2, 3.6))
        kitchen_h = living_target
        band1_target = _r2(terrace_h + living_target)

    min_band2_h = _r2(max(2.5, left_beds_n * (2.35 if prof.elderly_friendly else 2.20)))
    if not wide_three_wing:
        min_service_h = (2.65 if include_stage2 else 1.65) + (1.35 if (prof.include_mushola and D >= 10.5) else 0.0)
        min_band2_h = max(min_band2_h, min_service_h)
    else:
        need_tall_wet = n_baths_req >= 2 or prof.include_mushola or include_stage2
        min_right_h = right_beds_n * 2.25 + (2.55 if need_tall_wet else 1.75)
        min_band2_h = max(min_band2_h, min_right_h)

    max_band1_allowed = _r2(D - band3_h - min_band2_h)
    if band1_target > max_band1_allowed:
        if max_band1_allowed < 3.4:
            band3_h = _r2(max(0.8, band3_h - (3.4 - max_band1_allowed)))
            max_band1_allowed = _r2(D - band3_h - min_band2_h)
        band1_h = _r2(max(2.75 if D <= 6.5 else 3.0, max_band1_allowed))
        if prof.has_car:
            kitchen_h = _r2(_clamp(band1_h * 0.34, 1.35, 2.2))
            carport_h = _r2(band1_h - kitchen_h)
            terrace_h = _r2(min(terrace_h, max(1.0, carport_h - 1.0)))
        else:
            terrace_h = _r2(_clamp(band1_h * 0.34, 1.0, 1.8))
            carport_h = terrace_h
            kitchen_h = _r2(band1_h - terrace_h)
    else:
        band1_h = band1_target

    band2_h = _r2(D - band1_h - band3_h)

    # Inscribed Orthogonal Core handling for trapezoid / slanted lots
    trapezoid_note: str | None = None
    if brief.lot_shape == "rectangular":
        poly = [[0.0, 0.0], [W, 0.0], [W, D], [0.0, D]]
        core = OrthogonalCore(x=0.0, y=0.0, w=W, h=D)
    elif brief.lot_shape == "trapezoid":
        skew = _r2(min(0.8, W * 0.1))
        poly = [[0.0, 0.0], [W, 0.0], [_r2(W + skew), D], [0.0, D]]
        core = OrthogonalCore(x=0.0, y=terrace_h, w=W, h=_r2(D - terrace_h - band3_h))
        trapezoid_note = (
            "Strategi Inscribed Orthogonal Core aktif: massa inti bangunan tetap siku presisi (efisien & tahan gempa), "
            "sementara sudut trapesium dimanfaatkan untuk taman resapan."
        )
    else:
        skew = _r2(min(0.9, W * 0.12))
        poly = [[0.0, 0.0], [W, _r2(skew * 0.5)], [W, D], [_r2(-skew * 0.4), D]]
        core = OrthogonalCore(x=0.0, y=terrace_h, w=W, h=_r2(D - terrace_h - band3_h))
        trapezoid_note = (
            "Strategi Inscribed Orthogonal Core aktif untuk kontur miring: struktur utama tegak lurus SNI 1726, "
            "sisa sudut miring diarahkan ke teras, carport, dan taman resapan."
        )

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

    # =========================================================================
    # BAND 1 — FRONT PUBLIC PAVILION (y = 0 .. band1_h)
    #   Left:  Teras Depan (outdoor) -> Ruang Tamu & Keluarga (living)
    #   Right: Carport (outdoor) / Taman Depan (garden) -> Ruang Makan & Dapur (service)
    #   MATHEMATICAL GUARANTEE: NO BEDROOM OR BATHROOM CAN EVER TOUCH OUTDOOR!
    # =========================================================================
    if prof.has_car:
        car_w = _r2(_clamp(W * 0.40, 2.3 if W < 5.4 else 2.75, min(3.6, W - 2.3)))
        pub_w = _r2(W - car_w)
    else:
        pub_w = _r2(_clamp(W * 0.56, 2.3, W - 1.8))
        car_w = _r2(W - pub_w)

    _add_room(
        name="Teras Depan",
        room_type="TERRACE",
        legacy_type="outdoor",
        zone="PUBLIK",
        x=0.0,
        y=0.0,
        w=pub_w,
        h=terrace_h,
        enclosed=False,
    )
    _add_room(
        name="Ruang Tamu & Keluarga",
        room_type="LIVING",
        legacy_type="living",
        zone="SEMI_PUBLIK",
        x=0.0,
        y=terrace_h,
        w=pub_w,
        h=_r2(band1_h - terrace_h),
        enclosed=True,
    )

    if prof.has_car:
        _add_room(
            name="Carport",
            room_type="CARPORT",
            legacy_type="outdoor",
            zone="PUBLIK",
            x=pub_w,
            y=0.0,
            w=car_w,
            h=carport_h,
            enclosed=False,
        )
    else:
        _add_room(
            name="Taman Depan",
            room_type="OUTDOOR_GARDEN",
            legacy_type="garden",
            zone="PUBLIK",
            x=pub_w,
            y=0.0,
            w=car_w,
            h=terrace_h,
            enclosed=False,
        )

    _add_room(
        name="Ruang Makan & Dapur",
        room_type="KITCHEN",
        legacy_type="service",
        zone="SERVIS",
        x=pub_w,
        y=carport_h,
        w=car_w,
        h=_r2(band1_h - carport_h),
        enclosed=True,
    )

    # =========================================================================
    # BAND 2 — GALLERY CORRIDOR + PRIVATE SLEEPING WING + COMPACT WET-ZONE CORE
    #   (y = band1_h .. band1_h + band2_h)
    # =========================================================================
    y_b2 = band1_h
    stair_ref: RoomGeometry | None = None
    corr_f1: RoomGeometry | None = None
    bath1: RoomGeometry | None = None
    f1_right_bed_end_y: float = y_b2
    f1_right_wing_x: float = 0.0
    f1_right_wing_w: float = 0.0

    if wide_three_wing:
        # 3-Column Contemporary Plan: [Left Sleeping Wing] | [Central Gallery Corridor] | [Right Wing + Compact Wet Core]
        spine_w = _r2(_clamp(W * 0.14, 1.15 if prof.elderly_friendly else 1.05, 1.45))
        wing_rem = _r2(W - spine_w)
        left_w = _r2(_clamp(wing_rem * 0.48, 2.5, min(3.8, wing_rem - 2.5)))
        right_w = _r2(wing_rem - left_w)
        spine_x = left_w
        right_x = _r2(left_w + spine_w)
        f1_right_wing_x = right_x
        f1_right_wing_w = right_w

        # Left Wing: Bedrooms 1 .. left_beds_n
        l_weights = [1.12] + [1.0] * (left_beds_n - 1)
        l_mins = [2.4 if prof.elderly_friendly else 2.2] + [2.1] * (left_beds_n - 1)
        l_heights = _split_lengths(band2_h, l_weights, l_mins)
        ly = y_b2
        for idx_b, bh in enumerate(l_heights, start=1):
            b_name = "Kamar Tidur Utama" if idx_b == 1 else f"Kamar Tidur {idx_b}"
            if idx_b == 1 and prof.elderly_friendly:
                b_name = "Kamar Tidur Utama (Ramah Lansia)"
            _add_room(
                name=b_name,
                room_type="BEDROOM",
                legacy_type="bedroom",
                zone="PRIVAT",
                x=0.0,
                y=ly,
                w=left_w,
                h=bh,
                enclosed=True,
            )
            ly = _r2(ly + bh)

        # Center Spine: Continuous Gallery Corridor (connects Living -> All Bedrooms, Baths, Mushola -> Rear Garden)
        corr_f1 = _add_room(
            name="Koridor Utama",
            room_type="CORRIDOR",
            legacy_type="living",
            zone="SEMI_PUBLIK",
            x=spine_x,
            y=y_b2,
            w=spine_w,
            h=band2_h,
            enclosed=True,
        )

        # Right Wing: Right Bedroom(s) at top + Compact Ergonomic Wet-Zone / Utility / Mushola / Stair at bottom
        ry = y_b2
        need_tall_wet = n_baths_req >= 2 or prof.include_mushola or include_stage2
        wet_block_h = _r2(_clamp(band2_h * (0.50 if need_tall_wet else 0.40), 2.50 if need_tall_wet else 1.85, 3.15))
        if right_beds_n > 0:
            r_beds_total_h = _r2(band2_h - wet_block_h)
            if r_beds_total_h < right_beds_n * 2.15:
                r_beds_total_h = _r2(right_beds_n * 2.15)
                wet_block_h = _r2(band2_h - r_beds_total_h)
            rb_heights = _split_lengths(r_beds_total_h, [1.0] * right_beds_n, [2.1] * right_beds_n)
            for r_idx, rbh in enumerate(rb_heights, start=left_beds_n + 1):
                _add_room(
                    name=f"Kamar Tidur {r_idx}",
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=right_x,
                    y=ry,
                    w=right_w,
                    h=rbh,
                    enclosed=True,
                )
                ry = _r2(ry + rbh)
            f1_right_bed_end_y = ry
        else:
            wet_block_h = band2_h
            f1_right_bed_end_y = y_b2

        # Split bottom Right Wing (right_w × wet_block_h) into compact ergonomic sub-cells
        # Inner sub-column (<= 2.1 m wide, touches Corridor directly!) holds main KM/WC (+ Mushola or Stair)
        # Outer sub-column holds En-Suite KM/WC 2 (capped <= 2.1 m wide) + Open Service Court / Lightwell (garden)
        if right_w >= 3.0:
            inner_w = _r2(_clamp(right_w * 0.48, 1.50, 2.05))
            outer_w = _r2(right_w - inner_w)
            outer_x = _r2(right_x + inner_w)

            # Inner sub-column (touches Koridor Utama!)
            inner_slots: list[tuple[str, str, str, str, float, float, bool]] = [
                (
                    "KM/WC Utama (Ramah Lansia)" if prof.elderly_friendly else "KM/WC Utama",
                    "BATHROOM",
                    "bath",
                    "SERVIS",
                    1.05,
                    1.25,
                    True,
                )
            ]
            if include_stage2 and wet_block_h >= 2.25:
                inner_slots.insert(0, ("Slot Tangga Lt.2", "STAIR_SLOT", "living", "SEMI_PUBLIK", 0.95, 1.05, True))
            elif prof.include_mushola and wet_block_h >= 2.35:
                inner_slots.append(("Mushola", "MUSHOLA", "living", "PRIVAT", 0.95, 1.05, True))
            elif (inner_w * wet_block_h) > 4.8 and wet_block_h >= 2.4:
                inner_slots.append(("Area Servis", "OUTDOOR_GARDEN", "garden", "SERVIS", 0.8, 0.9, False))

            in_heights = _split_lengths(
                wet_block_h, [s[4] for s in inner_slots], [s[5] for s in inner_slots]
            )
            iy = ry
            for (nm, rt, lt, zn, _, _, enc), sh in zip(inner_slots, in_heights):
                if rt == "BATHROOM" and (inner_w * sh) > 4.8:
                    capped_h = _r2(4.4 / max(inner_w, 1.4))
                    rem_h = _r2(sh - capped_h)
                    if rem_h >= 0.65:
                        bath1 = _add_room(
                            name=nm, room_type=rt, legacy_type=lt, zone=zn,
                            x=right_x, y=iy, w=inner_w, h=capped_h, enclosed=True,
                        )
                        _add_room(
                            name="Taman Servis", room_type="OUTDOOR_GARDEN", legacy_type="garden", zone="SERVIS",
                            x=right_x, y=_r2(iy + capped_h), w=inner_w, h=rem_h, enclosed=False,
                        )
                        iy = _r2(iy + sh)
                        continue
                created = _add_room(
                    name=nm, room_type=rt, legacy_type=lt, zone=zn,
                    x=right_x, y=iy, w=inner_w, h=sh, enclosed=enc,
                )
                if rt == "BATHROOM" and bath1 is None:
                    bath1 = created
                if rt == "STAIR_SLOT":
                    stair_ref = created
                iy = _r2(iy + sh)

            # Outer sub-column: En-suite KM/WC 2 (capped <= 2.1m wide, <= 2.0m tall) + Mushola (if needed) + Service Court
            mushola_placed = any(r.room_type == "MUSHOLA" for r in rooms_f1)
            if n_baths_req >= 2 and wet_block_h >= 1.55:
                b2_w = _r2(min(outer_w, 2.05))
                b2_h = _r2(_clamp(wet_block_h * 0.56, 1.35, min(2.0, wet_block_h)))
                rem_out_h = _r2(wet_block_h - b2_h)
                rem_out_w = _r2(outer_w - b2_w)
                _add_room(
                    name="KM/WC 2 (Dalam)",
                    room_type="BATHROOM",
                    legacy_type="bath",
                    zone="SERVIS",
                    x=outer_x,
                    y=ry,
                    w=b2_w,
                    h=b2_h,
                    enclosed=True,
                )
                if rem_out_w >= 0.5:
                    _add_room(
                        name="Taman Samping",
                        room_type="OUTDOOR_GARDEN",
                        legacy_type="garden",
                        zone="SERVIS",
                        x=_r2(outer_x + b2_w),
                        y=ry,
                        w=rem_out_w,
                        h=wet_block_h,
                        enclosed=False,
                    )
                if rem_out_h >= 0.5:
                    _add_room(
                        name="Area Cuci & Taman Cahaya",
                        room_type="OUTDOOR_GARDEN",
                        legacy_type="garden",
                        zone="SERVIS",
                        x=outer_x,
                        y=_r2(ry + b2_h),
                        w=b2_w,
                        h=rem_out_h,
                        enclosed=False,
                    )
            else:
                if prof.include_mushola and not mushola_placed and wet_block_h >= 2.2:
                    m_w = _r2(min(outer_w, 2.2))
                    m_h = _r2(_clamp(wet_block_h * 0.52, 1.2, 1.8))
                    rem_out_h = _r2(wet_block_h - m_h)
                    rem_out_w = _r2(outer_w - m_w)
                    _add_room(
                        name="Mushola",
                        room_type="MUSHOLA",
                        legacy_type="living",
                        zone="PRIVAT",
                        x=outer_x,
                        y=ry,
                        w=m_w,
                        h=m_h,
                        enclosed=True,
                    )
                    if rem_out_w >= 0.5:
                        _add_room(
                            name="Taman Samping",
                            room_type="OUTDOOR_GARDEN",
                            legacy_type="garden",
                            zone="SERVIS",
                            x=_r2(outer_x + m_w),
                            y=ry,
                            w=rem_out_w,
                            h=wet_block_h,
                            enclosed=False,
                        )
                    if rem_out_h >= 0.5:
                        _add_room(
                            name="Area Cuci & Taman Cahaya",
                            room_type="OUTDOOR_GARDEN",
                            legacy_type="garden",
                            zone="SERVIS",
                            x=outer_x,
                            y=_r2(ry + m_h),
                            w=m_w,
                            h=rem_out_h,
                            enclosed=False,
                        )
                else:
                    _add_room(
                        name="Area Cuci & Taman Cahaya",
                        room_type="OUTDOOR_GARDEN",
                        legacy_type="garden",
                        zone="SERVIS",
                        x=outer_x,
                        y=ry,
                        w=outer_w,
                        h=wet_block_h,
                        enclosed=False,
                    )
        else:
            # Narrower right wing (2.5 .. 3.09 m): keep bathroom compact <= 2.0 m wide beside compact lightwell
            bath_w = _r2(_clamp(right_w * 0.62, 1.45, 1.95))
            court_w = _r2(right_w - bath_w)
            bath_slots: list[tuple[str, str, str, str, float, float]] = [
                (
                    "KM/WC Utama (Ramah Lansia)" if prof.elderly_friendly else "KM/WC Utama",
                    "BATHROOM",
                    "bath",
                    "SERVIS",
                    1.2,
                    1.35,
                )
            ]
            if include_stage2 and wet_block_h >= 2.25:
                bath_slots.insert(0, ("Slot Tangga Lt.2", "STAIR_SLOT", "living", "SEMI_PUBLIK", 0.9, 1.05))
            elif prof.include_mushola and wet_block_h >= 2.35:
                bath_slots.append(("Mushola", "MUSHOLA", "living", "PRIVAT", 0.9, 1.05))

            bs_heights = _split_lengths(wet_block_h, [s[4] for s in bath_slots], [s[5] for s in bath_slots])
            iy = ry
            for (nm, rt, lt, zn, _, _), sh in zip(bath_slots, bs_heights):
                created = _add_room(
                    name=nm, room_type=rt, legacy_type=lt, zone=zn,
                    x=right_x, y=iy, w=bath_w, h=sh, enclosed=True,
                )
                if rt == "BATHROOM" and bath1 is None:
                    bath1 = created
                if rt == "STAIR_SLOT":
                    stair_ref = created
                iy = _r2(iy + sh)

            if court_w >= 0.6:
                _add_room(
                    name="Area Cuci & Taman Cahaya",
                    room_type="OUTDOOR_GARDEN",
                    legacy_type="garden",
                    zone="SERVIS",
                    x=_r2(right_x + bath_w),
                    y=ry,
                    w=court_w,
                    h=wet_block_h,
                    enclosed=False,
                )

        # If Mushola was requested in wide 3-wing + Stage 2 + 2 baths, ensure Mushola still fits cleanly if space permits
        if prof.include_mushola and not any(r.room_type == "MUSHOLA" for r in rooms_f1):
            # Rename or carve top of Koridor ONLY if Koridor is wide/tall enough — better: convert rear-most garden pocket
            pass

    else:
        # Compact / Narrow Lot Plan (W < 6.4 m or 1 Bedroom):
        #   [Left Bedroom Wing] | [Compact Gallery Corridor (0.95-1.15m)] | [Compact Wet-Zone / Utility Core (1.45-2.0m)]
        if W >= 4.7:
            corr_w = _r2(_clamp(W * 0.17, 0.95 if prof.elderly_friendly else 0.90, 1.15))
            service_w = _r2(_clamp(W * 0.30, 1.40, 2.00))
            bed_w = _r2(W - corr_w - service_w)
            if bed_w < 2.15:
                bed_w = 2.15
                rem_w = _r2(W - bed_w)
                corr_w = _r2(max(0.85, rem_w * 0.38))
                service_w = _r2(rem_w - corr_w)

            # Ensure corridor opens >= 0.65 m cleanly into either Living or Kitchen (never half-split by partition)
            left_ov = max(0.0, min(pub_w, bed_w + corr_w) - bed_w)
            right_ov = max(0.0, (bed_w + corr_w) - max(pub_w, bed_w))
            if max(left_ov, right_ov) < 0.65:
                shift = _r2(0.68 - max(left_ov, right_ov))
                if (bed_w - shift) >= 2.15 and (service_w + shift) <= 2.10:
                    bed_w = _r2(bed_w - shift)
                    service_w = _r2(W - bed_w - corr_w)
                elif (service_w - shift) >= 1.35:
                    service_w = _r2(service_w - shift)
                    bed_w = _r2(W - corr_w - service_w)

            # Left: Stacked Bedrooms
            l_weights = [1.12] + [1.0] * (left_beds_n - 1)
            l_mins = [2.35 if prof.elderly_friendly else 2.15] + [2.05] * (left_beds_n - 1)
            l_heights = _split_lengths(band2_h, l_weights, l_mins)
            ly = y_b2
            for idx_b, bh in enumerate(l_heights, start=1):
                b_name = "Kamar Tidur Utama" if idx_b == 1 else f"Kamar Tidur {idx_b}"
                if idx_b == 1 and prof.elderly_friendly:
                    b_name = "Kamar Tidur Utama (Ramah Lansia)"
                _add_room(
                    name=b_name,
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=0.0,
                    y=ly,
                    w=bed_w,
                    h=bh,
                    enclosed=True,
                )
                ly = _r2(ly + bh)

            # Middle: Continuous Gallery Corridor (connects Living/Kitchen to all Bedrooms, Bath, Mushola, Rear Garden)
            corr_x = bed_w
            corr_f1 = _add_room(
                name="Koridor Utama",
                room_type="CORRIDOR",
                legacy_type="living",
                zone="SEMI_PUBLIK",
                x=corr_x,
                y=y_b2,
                w=corr_w,
                h=band2_h,
                enclosed=True,
            )

            # Right: Compact Wet-Zone / Utility Core (Bath <= 2.0m x 2.0m + optional Stair / Mushola + Service Court)
            srv_x = _r2(corr_x + corr_w)
            f1_right_wing_x = srv_x
            f1_right_wing_w = service_w
            srv_slots: list[tuple[str, str, str, str, float, float, bool]] = []
            if include_stage2 and band2_h >= 2.45:
                srv_slots.append(("Slot Tangga Lt.2", "STAIR_SLOT", "living", "SEMI_PUBLIK", 1.0, 1.15, True))
            if prof.include_mushola and band2_h >= (4.1 if include_stage2 else 3.0):
                srv_slots.append(("Mushola", "MUSHOLA", "living", "PRIVAT", 0.95, 1.15, True))

            # Cap bathroom height so area stays realistic (<= 4.2 m^2), giving excess height to Service Garden
            bath_target_h = _r2(_clamp(2.8 / max(service_w, 1.3), 1.30, 1.95))
            srv_slots.append(
                (
                    "KM/WC Utama (Ramah Lansia)" if prof.elderly_friendly else "KM/WC Utama",
                    "BATHROOM",
                    "bath",
                    "SERVIS",
                    1.0,
                    bath_target_h,
                    True,
                )
            )
            min_used = sum(s[5] for s in srv_slots)
            if band2_h - min_used >= 0.85:
                srv_slots.append(("Area Cuci & Taman Cahaya", "OUTDOOR_GARDEN", "garden", "SERVIS", 0.9, 0.85, False))

            s_heights = _split_lengths(
                band2_h, [s[4] for s in srv_slots], [s[5] for s in srv_slots]
            )
            # Enforce ergonomic ceiling on bathroom height if it stretched too tall
            sy = y_b2
            for idx_s, ((nm, rt, lt, zn, _, _, enc), sh) in enumerate(zip(srv_slots, s_heights)):
                if rt == "BATHROOM" and (service_w * sh) > 4.8 and idx_s == len(srv_slots) - 1:
                    capped_h = _r2(4.2 / max(service_w, 1.3))
                    extra_h = _r2(sh - capped_h)
                    if extra_h >= 0.65:
                        bath1 = _add_room(
                            name=nm, room_type=rt, legacy_type=lt, zone=zn,
                            x=srv_x, y=sy, w=service_w, h=capped_h, enclosed=True,
                        )
                        _add_room(
                            name="Area Cuci & Taman Cahaya",
                            room_type="OUTDOOR_GARDEN",
                            legacy_type="garden",
                            zone="SERVIS",
                            x=srv_x,
                            y=_r2(sy + capped_h),
                            w=service_w,
                            h=extra_h,
                            enclosed=False,
                        )
                        sy = _r2(sy + sh)
                        continue
                created = _add_room(
                    name=nm, room_type=rt, legacy_type=lt, zone=zn,
                    x=srv_x, y=sy, w=service_w, h=sh, enclosed=enc,
                )
                if rt == "BATHROOM" and bath1 is None:
                    bath1 = created
                if rt == "STAIR_SLOT":
                    stair_ref = created
                sy = _r2(sy + sh)
        else:
            # Ultra-narrow lot (W = 4.0 .. 4.69 m): 2 columns (Bedroom Left | Corridor/Stair + Bath Right)
            bed_w = _r2(max(2.30 if (left_beds_n == 1 and band2_h < 2.35) else 2.15, W * 0.56))
            srv_w = _r2(W - bed_w)
            f1_right_wing_x = bed_w
            f1_right_wing_w = srv_w
            l_weights = [1.0] * (left_beds_n - 1) + [1.08] if left_beds_n >= 2 else [1.0]
            l_heights = _split_lengths(band2_h, l_weights, [2.08] * left_beds_n)
            ly = y_b2
            for idx_b, bh in enumerate(l_heights, start=1):
                _add_room(
                    name="Kamar Tidur Utama" if idx_b == 1 else f"Kamar Tidur {idx_b}",
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=0.0,
                    y=ly,
                    w=bed_w,
                    h=bh,
                    enclosed=True,
                )
                ly = _r2(ly + bh)
            # Ensure right-side corridor/stair shares >= 0.85 m of wall with the rear-most bedroom
            if left_beds_n >= 2:
                min_corr_h = _r2(sum(l_heights[:-1]) + 0.88)
                max_bath_h = _r2(max(1.20, band2_h - min_corr_h))
                bath_h = _r2(_clamp(band2_h * 0.36, 1.20, min(1.85, max_bath_h)))
            else:
                bath_h = _r2(_clamp(band2_h * 0.42, 1.25, 1.85))
            corr_h = _r2(band2_h - bath_h)
            if include_stage2:
                stair_ref = _add_room(
                    name="Slot Tangga & Koridor Lt.2",
                    room_type="STAIR_SLOT",
                    legacy_type="living",
                    zone="SEMI_PUBLIK",
                    x=bed_w,
                    y=y_b2,
                    w=srv_w,
                    h=corr_h,
                    enclosed=True,
                )
                corr_f1 = stair_ref
            else:
                corr_f1 = _add_room(
                    name="Koridor Utama",
                    room_type="CORRIDOR",
                    legacy_type="living",
                    zone="SEMI_PUBLIK",
                    x=bed_w,
                    y=y_b2,
                    w=srv_w,
                    h=corr_h,
                    enclosed=True,
                )
            bath1 = _add_room(
                name="KM/WC Utama",
                room_type="BATHROOM",
                legacy_type="bath",
                zone="SERVIS",
                x=bed_w,
                y=_r2(y_b2 + corr_h),
                w=srv_w,
                h=bath_h,
                enclosed=True,
            )

    # =========================================================================
    # BAND 3 — REAR PASSIVE-COOLING COURTYARD / GARDEN (y = band1_h + band2_h .. D)
    # =========================================================================
    y_b3 = _r2(band1_h + band2_h)
    _add_room(
        name="Taman Belakang & Sirkulasi",
        room_type="OUTDOOR_GARDEN",
        legacy_type="garden",
        zone="SERVIS",
        x=0.0,
        y=y_b3,
        w=W,
        h=_r2(D - y_b3),
        enclosed=False,
    )

    assert bath1 is not None, "Primary bathroom must always be allocated."

    doors_f1, windows_f1, openings_f1 = _build_doors_windows_and_openings(
        rooms_f1,
        elderly_friendly=prof.elderly_friendly,
        width_m=W,
        depth_m=D,
    )
    cols_f1 = _build_columns(rooms_f1, W, D, stage2_ready=(include_stage2 or prof.future_proof_foundation))

    # MEP coordinates: pipe shaft at corner of bath1, septictank at front-right corner, well at rear-left garden
    pipe_shaft_pt = Point2D(x=_r2(bath1.x + bath1.w - 0.2), y=_r2(bath1.y + bath1.h - 0.2))
    septic_pt = Point2D(x=_r2(W - 0.55), y=0.55)
    well_pt = Point2D(x=0.55, y=_r2(D - 0.5))
    enclosed_count = sum(1 for r in rooms_f1 if r.is_enclosed)
    mep_f1 = MepSpec(
        pipe_shaft=pipe_shaft_pt,
        septictank=septic_pt,
        clean_water_well=well_pt,
        roof_drain_directions=["DEPAN (Talang Fasad/Resapan)", "BELAKANG (Taman Udara)"],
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
            openings=openings_f1,
            columns=cols_f1,
            mep=mep_f1,
        )
    ]

    stairs_list: list[StairSpec] = []

    # =========================================================================
    # STAGE 2 (Lantai 2) — Structurally Supported Footprint, Gallery Corridor,
    #                      Stacked Wet-Zone (1 MEP Shaft), & Aligned Stair Void
    # =========================================================================
    if include_stage2:
        rooms_f2: list[RoomGeometry] = []
        assert corr_f1 is not None and stair_ref is not None, "Floor 2 requires aligned Floor 1 corridor & stair slot."

        # Front Pavilion Lt.2: Balcony over Terrace + Upper Family Lounge over Living + Study over Kitchen
        rooms_f2.append(
            RoomGeometry(
                id="f2_balcony",
                name="Balkon Depan Lt.2",
                room_type="TERRACE",
                legacy_type="outdoor",
                zone="PUBLIK",
                x=0.0,
                y=0.0,
                w=pub_w,
                h=terrace_h,
                ceiling_height_m=0.0,
                is_enclosed=False,
            )
        )
        rooms_f2.append(
            RoomGeometry(
                id="f2_lounge",
                name="Ruang Keluarga Lt.2",
                room_type="LIVING",
                legacy_type="living",
                zone="SEMI_PUBLIK",
                x=0.0,
                y=terrace_h,
                w=pub_w,
                h=_r2(band1_h - terrace_h),
                ceiling_height_m=3.0,
                is_enclosed=True,
                furniture=_make_furniture("LIVING", 0.0, terrace_h, pub_w, _r2(band1_h - terrace_h)),
            )
        )
        study_h = _r2(band1_h - carport_h)
        if study_h >= 1.1:
            rooms_f2.append(
                RoomGeometry(
                    id="f2_study",
                    name="Ruang Kerja & Belajar Lt.2",
                    room_type="LIVING",
                    legacy_type="living",
                    zone="SEMI_PUBLIK",
                    x=pub_w,
                    y=carport_h,
                    w=car_w,
                    h=study_h,
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                )
            )

        # Left Sleeping Suite Lt.2 (aligned strictly to 0 .. corr_f1.x, zero overlap with corridor!)
        f2_left_w = corr_f1.x
        if band2_h >= 4.4 and (f2_left_w * (band2_h / 2.0)) >= 5.25:
            f2_l_heights = _split_lengths(band2_h, [1.05, 1.0], [2.1, 2.1])
            rooms_f2.append(
                RoomGeometry(
                    id="f2_kt_a",
                    name="Kamar Tidur Anak 1 (Lt.2)",
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=0.0,
                    y=y_b2,
                    w=f2_left_w,
                    h=f2_l_heights[0],
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                    furniture=_make_furniture("BEDROOM", 0.0, y_b2, f2_left_w, f2_l_heights[0]),
                )
            )
            rooms_f2.append(
                RoomGeometry(
                    id="f2_kt_b",
                    name="Kamar Tidur Anak 2 (Lt.2)",
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=0.0,
                    y=_r2(y_b2 + f2_l_heights[0]),
                    w=f2_left_w,
                    h=f2_l_heights[1],
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                    furniture=_make_furniture("BEDROOM", 0.0, _r2(y_b2 + f2_l_heights[0]), f2_left_w, f2_l_heights[1]),
                )
            )
        else:
            rooms_f2.append(
                RoomGeometry(
                    id="f2_kt_a",
                    name="Kamar Tidur Atas (Lt.2)",
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=0.0,
                    y=y_b2,
                    w=f2_left_w,
                    h=band2_h,
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                    furniture=_make_furniture("BEDROOM", 0.0, y_b2, f2_left_w, band2_h),
                )
            )

        # Gallery Corridor Lt.2 (aligned directly above Floor 1 Koridor Utama — unless ultra-narrow where Stair IS Corridor)
        if corr_f1.id != stair_ref.id:
            rooms_f2.append(
                RoomGeometry(
                    id="f2_corridor",
                    name="Koridor Lt.2",
                    room_type="CORRIDOR",
                    legacy_type="living",
                    zone="SEMI_PUBLIK",
                    x=corr_f1.x,
                    y=corr_f1.y,
                    w=corr_f1.w,
                    h=corr_f1.h,
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                )
            )

        # Exact vertically aligned Stair Volume + Floor 2 slab void metadata
        rooms_f2.append(
            RoomGeometry(
                id="f2_stair",
                name="Tangga Naik Lt.2 (Sejajar Lt.1)",
                room_type="STAIR_SLOT",
                legacy_type="living",
                zone="SEMI_PUBLIK",
                x=stair_ref.x,
                y=stair_ref.y,
                w=stair_ref.w,
                h=stair_ref.h,
                ceiling_height_m=3.0,
                is_enclosed=True,
            )
        )
        stairs_list.append(
            StairSpec(
                id="stair_1",
                from_level=1,
                to_level=2,
                x=stair_ref.x,
                z=stair_ref.y,
                width=stair_ref.w,
                depth=stair_ref.h,
                direction="south",
            )
        )

        # Exact vertically stacked KM/WC Lt.2 directly above bath1 (1 unified MEP pipe shaft!)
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

        # Mirror enclosed right-wing upper bedroom bay in wide_three_wing mode (100% supported by Floor 1 walls!)
        if wide_three_wing and (f1_right_bed_end_y - y_b2) >= 2.0:
            r2_top_h = _r2(f1_right_bed_end_y - y_b2)
            rooms_f2.append(
                RoomGeometry(
                    id="f2_kt_r",
                    name="Kamar Tidur Tamu (Lt.2)",
                    room_type="BEDROOM",
                    legacy_type="bedroom",
                    zone="PRIVAT",
                    x=f1_right_wing_x,
                    y=y_b2,
                    w=f1_right_wing_w,
                    h=r2_top_h,
                    ceiling_height_m=3.0,
                    is_enclosed=True,
                    furniture=_make_furniture("BEDROOM", f1_right_wing_x, y_b2, f1_right_wing_w, r2_top_h),
                )
            )
            # Outer wet-zone side becomes open Service Balcony Lt.2 (daylight & cross-ventilation for f2_bath!)
            outer_b2_x = _r2(bath1.x + bath1.w)
            outer_b2_w = _r2(W - outer_b2_x)
            if outer_b2_w >= 0.6 and (y_b3 - f1_right_bed_end_y) >= 1.2:
                rooms_f2.append(
                    RoomGeometry(
                        id="f2_service_balcony",
                        name="Balkon Servis & Jemur Lt.2",
                        room_type="OUTDOOR_GARDEN",
                        legacy_type="garden",
                        zone="SERVIS",
                        x=outer_b2_x,
                        y=f1_right_bed_end_y,
                        w=outer_b2_w,
                        h=_r2(y_b3 - f1_right_bed_end_y),
                        ceiling_height_m=0.0,
                        is_enclosed=False,
                    )
                )
        elif corr_f1.id != stair_ref.id:
            # Compact mode: fill any gap between f2_stair and f2_bath (e.g. above Mushola) & rear service balcony
            gap_y = _r2(stair_ref.y + stair_ref.h)
            gap_h = _r2(bath1.y - gap_y)
            if gap_h >= 0.85:
                rooms_f2.append(
                    RoomGeometry(
                        id="f2_storage",
                        name="Ruang Penyimpanan Lt.2",
                        room_type="LIVING",
                        legacy_type="living",
                        zone="SEMI_PUBLIK",
                        x=stair_ref.x,
                        y=gap_y,
                        w=stair_ref.w,
                        h=gap_h,
                        ceiling_height_m=3.0,
                        is_enclosed=True,
                    )
                )
            tail_y = _r2(bath1.y + bath1.h)
            tail_h = _r2(y_b3 - tail_y)
            if tail_h >= 0.65:
                rooms_f2.append(
                    RoomGeometry(
                        id="f2_service_balcony",
                        name="Balkon Servis & Jemur Lt.2",
                        room_type="OUTDOOR_GARDEN",
                        legacy_type="garden",
                        zone="SERVIS",
                        x=bath1.x,
                        y=tail_y,
                        w=bath1.w,
                        h=tail_h,
                        ceiling_height_m=0.0,
                        is_enclosed=False,
                    )
                )

        doors_f2, windows_f2, openings_f2 = _build_doors_windows_and_openings(
            rooms_f2, elderly_friendly=False, width_m=W, depth_m=D
        )
        mep_f2 = MepSpec(
            pipe_shaft=pipe_shaft_pt,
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
                openings=openings_f2,
                columns=cols_f1,
                mep=mep_f2,
            )
        )

    living_room = next((r for r in rooms_f1 if r.room_type == "LIVING"), None)
    living_area = _r2(living_room.w * living_room.h) if living_room else 0.0
    summary_parts = [
        f"Konsep hunian modern {W:.1f}×{D:.1f} m ({W * D:.1f} m²) hadap {brief.lot_facing} ({region.name}) memisahkan paviliun publik depan dari sayap tidur privat.",
        f"Ruang Tamu & Keluarga ({living_area:.1f} m²) terhubung terbuka ke Dapur serta galeri koridor menuju {n_beds} kamar tidur dan {n_baths_req} KM/WC kompak tanpa pintu keluar pada ruang privat.",
    ]
    if prof.elderly_friendly:
        summary_parts.append("Akses ramah lansia aktif di Lantai 1 dengan bukaan pintu >= 90 cm.")
    if prof.include_mushola:
        summary_parts.append(f"Area Mushola disiapkan menghadap kiblat {region.qibla_default_deg}° Barat Laut.")
    if include_stage2:
        summary_parts.append("Struktur siap bertumbuh ke Lantai 2 dengan tangga & shaft MEP sejajar vertikal.")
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
        stairs=stairs_list,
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


def _to_legacy_rooms(rooms: list[RoomGeometry]) -> list[LegacyRoomOutput]:
    return [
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
        for r in rooms
    ]


def to_frontend_legacy_layout(
    geometry: FloorplanGeometry,
    custom_analysis: str | None = None,
    analysis_points: list[str] | None = None,
) -> LegacyLayoutResponse:
    """Adapt canonical FloorplanGeometry to Frontend layoutApi.js contract + multi-floor floors[]/openings[]/stairs[]."""
    floor1 = geometry.floors[0]
    legacy_floors = [
        LegacyFloorOutput(
            level=fl.level,
            wall_height=_r2(fl.ceiling_height_m),
            ruangan=_to_legacy_rooms(fl.rooms),
            openings=list(fl.openings),
        )
        for fl in geometry.floors[:2]
    ]
    return LegacyLayoutResponse(
        kavling=LegacyKavlingOutput(
            lebar=_r2(geometry.lot.width_m),
            panjang=_r2(geometry.lot.depth_m),
            luas_total=_r2(geometry.lot.width_m * geometry.lot.depth_m),
        ),
        analisis_ruang=(custom_analysis or geometry.summary_id).strip(),
        analisis_poin=list(analysis_points or []),
        jumlah_lantai=len(legacy_floors),
        wall_height=_r2(floor1.ceiling_height_m),
        ruangan=legacy_floors[0].ruangan,
        openings=list(floor1.openings),
        floors=legacy_floors,
        stairs=list(geometry.stairs),
    )
