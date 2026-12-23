import * as THREE from 'three'
import { CSS2DObject } from 'three/examples/jsm/renderers/CSS2DRenderer.js'

const WALL_HEIGHT = 3.2
const WALL_THICKNESS = 0.09
const CONTACT_EPSILON = 0.035
const OUTDOOR_TYPES = new Set(['garden', 'outdoor'])
const ROOM_COLORS = {
  bedroom: 0x8ecbb2,
  bath: 0x91c7d2,
  living: 0xc4d28c,
  service: 0xe3bd83,
  outdoor: 0xc9d1a5,
  garden: 0x9bc58f,
}

function formatDimension(value) {
  return Number(value).toFixed(1).replace(/\.0$/, '')
}

function getRoomEdges(room) {
  return [
    { key: 'front', axis: 'x', start: room.x, length: room.w, constant: room.z },
    { key: 'back', axis: 'x', start: room.x, length: room.w, constant: room.z + room.l },
    { key: 'left', axis: 'z', start: room.z, length: room.l, constant: room.x },
    { key: 'right', axis: 'z', start: room.z, length: room.l, constant: room.x + room.w },
  ]
}

function findSharedEdge(first, second) {
  const verticalContacts = [
    { firstEdge: 'left', secondEdge: 'right', lineA: first.x, lineB: second.x + second.w },
    { firstEdge: 'right', secondEdge: 'left', lineA: first.x + first.w, lineB: second.x },
  ]

  for (const contact of verticalContacts) {
    if (Math.abs(contact.lineA - contact.lineB) > CONTACT_EPSILON) continue
    const start = Math.max(first.z, second.z)
    const end = Math.min(first.z + first.l, second.z + second.l)
    if (end - start > 0.2) {
      return { axis: 'z', firstEdge: contact.firstEdge, secondEdge: contact.secondEdge, start, end }
    }
  }

  const horizontalContacts = [
    { firstEdge: 'front', secondEdge: 'back', lineA: first.z, lineB: second.z + second.l },
    { firstEdge: 'back', secondEdge: 'front', lineA: first.z + first.l, lineB: second.z },
  ]

  for (const contact of horizontalContacts) {
    if (Math.abs(contact.lineA - contact.lineB) > CONTACT_EPSILON) continue
    const start = Math.max(first.x, second.x)
    const end = Math.min(first.x + first.w, second.x + second.w)
    if (end - start > 0.2) {
      return { axis: 'x', firstEdge: contact.firstEdge, secondEdge: contact.secondEdge, start, end }
    }
  }

  return null
}

function addOpening(openings, room, edgeKey, worldStart, worldEnd, opening) {
  const edge = getRoomEdges(room).find((candidate) => candidate.key === edgeKey)
  if (!edge || worldEnd <= worldStart) return

  openings.get(room.id)[edgeKey].push({
    ...opening,
    start: Math.max(0, worldStart - edge.start),
    end: Math.min(edge.length, worldEnd - edge.start),
  })
}

/** Infer door and window openings from neighboring room rectangles and lot boundaries. */
export function createOpeningPlan(rooms, lotWidth, lotLength) {
  const openings = new Map(
    rooms.map((room) => [room.id, { front: [], back: [], left: [], right: [] }]),
  )

  for (let firstIndex = 0; firstIndex < rooms.length; firstIndex += 1) {
    for (let secondIndex = firstIndex + 1; secondIndex < rooms.length; secondIndex += 1) {
      const first = rooms[firstIndex]
      const second = rooms[secondIndex]
      const firstIsOutdoor = OUTDOOR_TYPES.has(first.tipe)
      const secondIsOutdoor = OUTDOOR_TYPES.has(second.tipe)
      if (firstIsOutdoor && secondIsOutdoor) continue

      const shared = findSharedEdge(first, second)
      if (!shared) continue

      const overlapLength = shared.end - shared.start
      const center = (shared.start + shared.end) / 2

      if (firstIsOutdoor || secondIsOutdoor) {
        const outdoorRoom = firstIsOutdoor ? first : second
        if (outdoorRoom.tipe !== 'outdoor') continue

        const indoorRoom = firstIsOutdoor ? second : first
        const indoorEdge = firstIsOutdoor ? shared.secondEdge : shared.firstEdge
        const halfWidth = Math.min(0.52, (overlapLength - 0.16) / 2)
        if (halfWidth < 0.275) continue

        addOpening(openings, indoorRoom, indoorEdge, center - halfWidth, center + halfWidth, {
          type: 'door',
          bottom: 0,
          top: 2.1,
          frame: true,
          leaf: true,
          swing: firstIndex % 2 === 0 ? -0.52 : 0.52,
        })
        continue
      }

      const openPlan =
        ['living', 'service'].includes(first.tipe) && ['living', 'service'].includes(second.tipe)
      const halfWidth = Math.min(openPlan ? 0.9 : 0.45, (overlapLength - 0.16) / 2)
      if (halfWidth < 0.275) continue

      const firstSide = {
        type: 'door',
        bottom: 0,
        top: openPlan ? 2.45 : 2.1,
        frame: true,
        leaf: !openPlan,
        swing: firstIndex % 2 === 0 ? -0.52 : 0.52,
      }
      const secondSide = { ...firstSide, frame: false, leaf: false }

      addOpening(
        openings,
        first,
        shared.firstEdge,
        center - halfWidth,
        center + halfWidth,
        firstSide,
      )
      addOpening(
        openings,
        second,
        shared.secondEdge,
        center - halfWidth,
        center + halfWidth,
        secondSide,
      )
    }
  }

  for (const room of rooms) {
    if (OUTDOOR_TYPES.has(room.tipe)) continue

    for (const edge of getRoomEdges(room)) {
      if (openings.get(room.id)[edge.key].length) continue

      const outsideNeighbor = rooms
        .filter((other) => OUTDOOR_TYPES.has(other.tipe))
        .map((other) => ({ other, shared: findSharedEdge(room, other) }))
        .filter(({ shared }) => shared?.firstEdge === edge.key)
        .sort((a, b) => {
          const firstLength = a.shared.end - a.shared.start
          const secondLength = b.shared.end - b.shared.start
          return secondLength - firstLength
        })[0]

      let exposureStart = 0
      let exposureEnd = edge.length
      if (outsideNeighbor) {
        exposureStart = outsideNeighbor.shared.start - edge.start
        exposureEnd = outsideNeighbor.shared.end - edge.start
      } else {
        const touchesLotEdge =
          (edge.key === 'front' && room.z <= CONTACT_EPSILON) ||
          (edge.key === 'back' && room.z + room.l >= lotLength - CONTACT_EPSILON) ||
          (edge.key === 'left' && room.x <= CONTACT_EPSILON) ||
          (edge.key === 'right' && room.x + room.w >= lotWidth - CONTACT_EPSILON)
        if (!touchesLotEdge) continue
      }

      const exposureLength = exposureEnd - exposureStart
      const width = Math.min(room.tipe === 'bath' ? 0.7 : 1.2, exposureLength - 0.2)
      if (width < 0.5) continue

      const center = (exposureStart + exposureEnd) / 2
      addOpening(
        openings,
        room,
        edge.key,
        edge.start + center - width / 2,
        edge.start + center + width / 2,
        { type: 'window', bottom: 0.95, top: 2.1, frame: true, leaf: false },
      )
    }
  }

  return openings
}

function createMesh(geometry, material, position, parent) {
  const mesh = new THREE.Mesh(geometry, material)
  mesh.position.set(...position)
  parent.add(mesh)
  return mesh
}

function createWallMaterial(xray, wallMaterials) {
  const material = new THREE.MeshStandardMaterial({
    color: 0xd8ded6,
    roughness: 0.73,
    transparent: xray,
    opacity: xray ? 0.24 : 1,
    depthWrite: !xray,
  })
  wallMaterials.push(material)
  return material
}

function addWallSpan(edge, start, end, bottom, top, parent, xray, wallMaterials) {
  const spanLength = end - start
  const spanHeight = top - bottom
  if (spanLength <= 0.01 || spanHeight <= 0.01) return

  const wallCenter = edge.start - WALL_THICKNESS / 2 + (start + end) / 2
  const centerY = (bottom + top) / 2
  const size =
    edge.axis === 'x'
      ? [spanLength, spanHeight, WALL_THICKNESS]
      : [WALL_THICKNESS, spanHeight, spanLength]
  const position =
    edge.axis === 'x' ? [wallCenter, centerY, edge.constant] : [edge.constant, centerY, wallCenter]

  createMesh(
    new THREE.BoxGeometry(...size),
    createWallMaterial(xray, wallMaterials),
    position,
    parent,
  )
}

function addFramePiece(edge, width, height, positionAlong, y, parent, material) {
  const size =
    edge.axis === 'x'
      ? [width, height, WALL_THICKNESS + 0.025]
      : [WALL_THICKNESS + 0.025, height, width]
  const position =
    edge.axis === 'x' ? [positionAlong, y, edge.constant] : [edge.constant, y, positionAlong]

  createMesh(new THREE.BoxGeometry(...size), material, position, parent)
}

function addOpeningFrame(edge, opening, parent) {
  if (!opening.frame) return

  const worldStart = edge.start + opening.start
  const worldEnd = edge.start + opening.end
  const openingWidth = worldEnd - worldStart
  const center = (worldStart + worldEnd) / 2
  const trimMaterial = new THREE.MeshStandardMaterial({
    color: opening.type === 'door' ? 0x987451 : 0x718a75,
    roughness: 0.62,
  })
  const jambWidth = opening.type === 'door' ? 0.065 : 0.045
  const topBar = opening.type === 'door' ? 0.07 : 0.045

  addFramePiece(
    edge,
    jambWidth,
    opening.top,
    worldStart + jambWidth / 2,
    opening.top / 2,
    parent,
    trimMaterial,
  )
  addFramePiece(
    edge,
    jambWidth,
    opening.top,
    worldEnd - jambWidth / 2,
    opening.top / 2,
    parent,
    trimMaterial,
  )
  addFramePiece(
    edge,
    openingWidth + jambWidth,
    topBar,
    center,
    opening.top - topBar / 2,
    parent,
    trimMaterial,
  )

  if (opening.type === 'door') {
    if (!opening.leaf) return

    const doorPivot = new THREE.Group()
    const doorMaterial = new THREE.MeshStandardMaterial({ color: 0xb18a61, roughness: 0.68 })
    const leafSize =
      edge.axis === 'x'
        ? [Math.max(0.1, openingWidth - 0.08), opening.top - 0.04, 0.035]
        : [0.035, opening.top - 0.04, Math.max(0.1, openingWidth - 0.08)]
    const leafPosition =
      edge.axis === 'x'
        ? [openingWidth / 2, (opening.top - 0.04) / 2, 0]
        : [0, (opening.top - 0.04) / 2, openingWidth / 2]
    const door = new THREE.Mesh(new THREE.BoxGeometry(...leafSize), doorMaterial)
    door.position.set(...leafPosition)
    doorPivot.position.set(
      edge.axis === 'x' ? worldStart : edge.constant,
      0,
      edge.axis === 'x' ? edge.constant : worldStart,
    )
    doorPivot.rotation.y = opening.swing || -0.5
    doorPivot.add(door)
    parent.add(doorPivot)
    return
  }

  const sillMaterial = trimMaterial.clone()
  const sillWidth = 0.045
  addFramePiece(
    edge,
    openingWidth + 0.02,
    sillWidth,
    center,
    opening.bottom + sillWidth / 2,
    parent,
    sillMaterial,
  )

  const glassMaterial = new THREE.MeshStandardMaterial({
    color: 0x8fcbd0,
    roughness: 0.2,
    metalness: 0.05,
    transparent: true,
    opacity: 0.58,
    side: THREE.DoubleSide,
  })
  const glassSize =
    edge.axis === 'x'
      ? [Math.max(0.1, openingWidth - 0.09), opening.top - opening.bottom - 0.09, 0.018]
      : [0.018, opening.top - opening.bottom - 0.09, Math.max(0.1, openingWidth - 0.09)]
  const glassPosition =
    edge.axis === 'x'
      ? [center, (opening.top + opening.bottom) / 2, edge.constant]
      : [edge.constant, (opening.top + opening.bottom) / 2, center]
  createMesh(new THREE.BoxGeometry(...glassSize), glassMaterial, glassPosition, parent)
}

function buildRoomWalls(room, roomOpenings, parent, xray, wallMaterials) {
  for (const edge of getRoomEdges(room)) {
    const effectiveLength = edge.length + WALL_THICKNESS
    const edgeOpenings = [...roomOpenings[edge.key]].sort((a, b) => a.start - b.start)
    let cursor = 0

    for (const opening of edgeOpenings) {
      const start = THREE.MathUtils.clamp(
        opening.start + WALL_THICKNESS / 2,
        cursor,
        effectiveLength,
      )
      const end = THREE.MathUtils.clamp(opening.end + WALL_THICKNESS / 2, start, effectiveLength)

      addWallSpan(edge, cursor, start, 0, WALL_HEIGHT, parent, xray, wallMaterials)
      addWallSpan(edge, start, end, 0, opening.bottom, parent, xray, wallMaterials)
      addWallSpan(edge, start, end, opening.top, WALL_HEIGHT, parent, xray, wallMaterials)
      addOpeningFrame(edge, opening, parent)
      cursor = end
    }

    addWallSpan(edge, cursor, effectiveLength, 0, WALL_HEIGHT, parent, xray, wallMaterials)
  }
}

function createRoomLabel(room, selectedId, roomLabels) {
  const element = document.createElement('div')
  element.className = `room-label${room.id === selectedId ? ' is-selected' : ''}`

  const name = document.createElement('strong')
  name.textContent = room.nama
  const dimensions = document.createElement('span')
  dimensions.textContent = `${formatDimension(room.w)} × ${formatDimension(room.l)} m`
  const area = document.createElement('small')
  area.textContent = `${formatDimension(room.w * room.l)} m²`
  element.append(name, dimensions, area)

  const label = new CSS2DObject(element)
  label.position.set(room.x + room.w / 2, 0.13, room.z + room.l / 2)
  roomLabels.set(room.id, element)
  return label
}

export function buildHouseModel({ layout, selectedId, showDimensions, xray, roof }) {
  const group = new THREE.Group()
  const wallMaterials = []
  const roomLabels = new Map()
  const lotWidth = Number(layout.kavling.lebar)
  const lotLength = Number(layout.kavling.panjang)
  const rooms = layout.ruangan || []
  const openings = createOpeningPlan(rooms, lotWidth, lotLength)

  const slab = new THREE.Mesh(
    new THREE.BoxGeometry(lotWidth, 0.12, lotLength),
    new THREE.MeshStandardMaterial({ color: 0xd5ded5, roughness: 0.88 }),
  )
  slab.position.set(lotWidth / 2, -0.07, lotLength / 2)
  group.add(slab)

  for (const room of rooms) {
    const floor = new THREE.Mesh(
      new THREE.BoxGeometry(room.w, 0.045, room.l),
      new THREE.MeshStandardMaterial({
        color: ROOM_COLORS[room.tipe] || 0x526c60,
        roughness: 0.84,
        transparent: OUTDOOR_TYPES.has(room.tipe),
        opacity: 0.84,
      }),
    )
    floor.position.set(room.x + room.w / 2, 0.015, room.z + room.l / 2)
    group.add(floor)

    if (showDimensions) group.add(createRoomLabel(room, selectedId, roomLabels))
    if (!OUTDOOR_TYPES.has(room.tipe)) {
      buildRoomWalls(room, openings.get(room.id), group, xray, wallMaterials)
    }
  }

  const roofMesh = new THREE.Mesh(
    new THREE.BoxGeometry(lotWidth, 0.14, lotLength),
    new THREE.MeshStandardMaterial({
      color: 0x718078,
      roughness: 0.62,
      transparent: true,
      opacity: xray ? 0.13 : 0.72,
      depthWrite: !xray,
    }),
  )
  roofMesh.position.set(lotWidth / 2, WALL_HEIGHT + 0.09, lotLength / 2)
  roofMesh.visible = roof
  group.add(roofMesh)

  return { group, roofMesh, wallMaterials, roomLabels }
}

export function disposeHouseModel(model) {
  model?.group.traverse((object) => {
    object.geometry?.dispose()
    if (object.isCSS2DObject) object.element.remove()
    if (Array.isArray(object.material)) object.material.forEach((material) => material.dispose())
    else object.material?.dispose()
  })
  model?.roomLabels.clear()
}
