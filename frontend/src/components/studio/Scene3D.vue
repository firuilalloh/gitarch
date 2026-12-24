<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { CSS2DRenderer } from 'three/examples/jsm/renderers/CSS2DRenderer.js'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { buildHouseModel, disposeHouseModel } from '../../services/threeModelBuilder.js'

const props = defineProps({
  layout: { type: Object, required: true },
  selectedId: { type: String, default: null },
  showDimensions: { type: Boolean, default: true },
  xray: Boolean,
  roof: Boolean,
})

const host = ref(null)
let renderer
let labelRenderer
let scene
let camera
let controls
let resizeObserver
let model
let animationFrame

function readStudioColor(name, fallback) {
  if (typeof window === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(`--color-studio-${name}`)
    .trim()
  return value || fallback
}

function clearModel() {
  if (!model) return
  scene.remove(model.group)
  disposeHouseModel(model)
  model = null
}

function buildModel(resetCamera = true) {
  if (!scene || !props.layout?.kavling) return
  clearModel()

  model = buildHouseModel({
    layout: props.layout,
    selectedId: props.selectedId,
    showDimensions: props.showDimensions,
    xray: props.xray,
    roof: props.roof,
  })
  scene.add(model.group)

  if (resetCamera && camera && controls) {
    const width = Number(props.layout.kavling.lebar)
    const length = Number(props.layout.kavling.panjang)
    camera.position.set(width * 1.25, Math.max(width, length) * 0.9, length * 1.25)
    controls.target.set(width / 2, 1, length / 2)
    controls.maxDistance = Math.max(width, length) * 3
    controls.minDistance = Math.max(width, length) * 0.55
    controls.update()
  }
}

function resize() {
  if (!host.value || !renderer || !camera) return
  const { width, height } = host.value.getBoundingClientRect()
  if (!width || !height) return

  renderer.setSize(width, height)
  labelRenderer?.setSize(width, height)
  camera.aspect = width / height
  camera.updateProjectionMatrix()
}

function updateRoomLabelSelection() {
  for (const [roomId, element] of model?.roomLabels || []) {
    element.classList.toggle('is-selected', roomId === props.selectedId)
  }
}

function updateSceneAppearance() {
  for (const material of model?.wallMaterials || []) {
    material.transparent = props.xray
    material.opacity = props.xray ? 0.24 : 1
    material.depthWrite = !props.xray
    material.needsUpdate = true
  }

  if (!model?.roofMesh) return
  model.roofMesh.visible = props.roof
  model.roofMesh.material.opacity = props.xray ? 0.13 : 0.72
  model.roofMesh.material.depthWrite = !props.xray
  model.roofMesh.material.needsUpdate = true
}

function animate() {
  animationFrame = requestAnimationFrame(animate)
  controls?.update()
  renderer?.render(scene, camera)
  labelRenderer?.render(scene, camera)
}

onMounted(() => {
  const studioTint = readStudioColor('tint', '#f6f7fc')
  const studioSurface = readStudioColor('surface', '#ffffff')
  const studioLine = readStudioColor('line', '#e4e6f0')
  const studioInk = readStudioColor('ink', '#1e1b4b')
  const studioAccent = readStudioColor('accent', '#6d67e4')

  scene = new THREE.Scene()
  scene.background = new THREE.Color(studioTint)
  scene.fog = new THREE.Fog(studioTint, 30, 75)
  camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200)
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.outputColorSpace = THREE.SRGBColorSpace
  host.value.appendChild(renderer.domElement)

  labelRenderer = new CSS2DRenderer()
  labelRenderer.domElement.className = 'room-label-layer'
  labelRenderer.domElement.style.pointerEvents = 'none'
  host.value.appendChild(labelRenderer.domElement)

  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.07
  controls.maxPolarAngle = Math.PI * 0.48
  controls.target.set(3, 1, 5)

  scene.add(
    new THREE.HemisphereLight(new THREE.Color(studioSurface), new THREE.Color(studioLine), 2.6),
  )
  const keyLight = new THREE.DirectionalLight(new THREE.Color(studioSurface), 2.8)
  keyLight.position.set(-6, 13, -8)
  keyLight.castShadow = true
  scene.add(keyLight)

  const fillLightColor = new THREE.Color(studioAccent).lerp(new THREE.Color(studioSurface), 0.6)
  const fillLight = new THREE.DirectionalLight(fillLightColor, 1.1)
  fillLight.position.set(8, 6, 12)
  scene.add(fillLight)

  const gridCenter = new THREE.Color(studioLine).lerp(new THREE.Color(studioInk), 0.2)
  const grid = new THREE.GridHelper(80, 80, gridCenter, new THREE.Color(studioLine))
  grid.position.y = -0.16
  scene.add(grid)

  resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(host.value)
  resize()
  buildModel()
  animate()
})

watch(
  () => props.layout,
  () => buildModel(),
  { deep: true },
)
watch(
  () => props.showDimensions,
  () => buildModel(false),
)
watch(() => props.selectedId, updateRoomLabelSelection)
watch(() => [props.xray, props.roof], updateSceneAppearance)

onBeforeUnmount(() => {
  cancelAnimationFrame(animationFrame)
  resizeObserver?.disconnect()
  controls?.dispose()
  clearModel()
  renderer?.dispose()
  renderer?.domElement?.remove()
  labelRenderer?.domElement?.remove()
})
</script>

<template>
  <div ref="host" class="scene-host" aria-label="Visualisasi 3D interaktif denah rumah">
    <div class="scene-hint">
      <span class="hint-orbit">↻</span> Putar dengan drag <i /> Zoom dengan scroll
    </div>
  </div>
</template>

<style scoped>
.scene-host {
  position: absolute;
  inset: 0;
  overflow: hidden;
}
.scene-host :deep(canvas) {
  display: block;
  width: 100%;
  height: 100%;
  outline: none;
}
.scene-hint {
  position: absolute;
  bottom: 18px;
  left: 18px;
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--color-studio-muted);
  font: 11px var(--font-mono);
  letter-spacing: 0.03em;
  pointer-events: none;
}
.scene-hint i {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--color-studio-accent);
}
.hint-orbit {
  font-size: 17px;
  color: var(--color-studio-accent);
}
</style>
