// The sample gearbox as one scene: it opens, its parts separate, and the gears turn at their true 20:80 ratio.
import * as T from 'three'
import {GLTFLoader} from './three/loaders/GLTFLoader.js'

const OUT_X = 125, ACCENT = 0xe2571e
const COLOR = {case: 0x8d9aa8, caps: 0x78838f, fasteners: 0x3d4650, in_shaft: 0xc3cad2, shaft: 0xc3cad2, wheel: 0xaab4bf, brg_in: 0xe3e7eb, brg_out: 0xe3e7eb, keys: 0x59636e, bushing: 0x98a3ae}
const TURNS_IN = p => p.part == 'in_shaft' || p.id == '003'
const TURNS_OUT = p => ['shaft', 'wheel', 'bushing'].includes(p.part) || p.id == '010' || p.id == '011'

// how far each solid travels: [with the housing, with the inner parts]
function travel(p, c) {
  const side = Math.sign(c.z) || 1, dx = c.x < 60 ? -1 : 1
  if (p.name.startsWith('Nap hop') || p.name.startsWith('Nut thong')) return [[0, 165, 0], [0, 45, 0]]
  if (p.name.startsWith('Than hop') || p.name.startsWith('Nut thao')) return [[0, -150, 0], [0, -35, 0]]
  if (p.name.startsWith('Bu long')) return [[0, 235, 0], [0, 60, 0]]
  if (p.name.startsWith('Vit nap')) return [[0, 0, side * 130], [dx * 12, 0, side * 95]]
  if (p.part == 'caps') return [[0, 0, side * 80], [dx * 12, 0, side * 80]]
  if (p.part == 'brg_in') return [[0, 0, 0], [-42, 0, side * 52]]
  if (p.part == 'brg_out') return [[0, 0, 0], [12, 0, side * 58]]
  if (p.part == 'in_shaft' || p.id == '003') return [[0, 0, 0], [-42, 0, 0]]
  if (p.part == 'bushing') return [[0, 0, 0], [12, 0, side * 30]]
  return [[0, 0, 0], [12, 0, 0]]
}

function studio(R) {
  const s = new T.Scene(), box = new T.BoxGeometry()
  const lamp = (x, y, z, w, h, d, k) => { const m = new T.Mesh(box, new T.MeshBasicMaterial({color: new T.Color(k, k, k)})); m.position.set(x, y, z); m.scale.set(w, h, d); s.add(m) }
  const room = new T.Mesh(box, new T.MeshBasicMaterial({color: 0x7d858e, side: T.BackSide})); room.scale.setScalar(20); s.add(room)
  lamp(0, 8, 0, 9, .2, 9, 7); lamp(-8, 2, 3, .2, 7, 6, 4); lamp(8, 1, -2, .2, 5, 5, 2); lamp(0, -8, 0, 12, .2, 12, .35)
  const g = new T.PMREMGenerator(R), t = g.fromScene(s, .03).texture
  g.dispose(); return t
}

export async function createStage(canvas, url = 'sample/model.glb') {
  const R = new T.WebGLRenderer({canvas, antialias: true, alpha: true}), S = new T.Scene(), C = new T.PerspectiveCamera(26, 1, 50, 6000)
  R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = 1.05
  S.environment = studio(R)
  const sun = new T.DirectionalLight(0xffffff, 1.5); sun.position.set(-.5, 1, .8); S.add(sun)
  const ink = new T.LineBasicMaterial({color: 0x14181d, transparent: true, opacity: .5}), world = new T.Group(); S.add(world)
  const gltf = await new GLTFLoader().loadAsync(url), parts = []
  gltf.scene.updateMatrixWorld(true)
  gltf.scene.traverse(o => {
    if (!o.isMesh) return
    const [id, part, name] = (o.userData.name || o.parent.userData.name || o.name).split('|'), g = o.geometry.clone().applyMatrix4(o.matrixWorld)
    g.computeBoundingBox()
    const c = g.boundingBox.getCenter(new T.Vector3()), p = {id, part, name}, out = TURNS_OUT(p)
    const pivot = new T.Vector3(out ? OUT_X : 0, 0, 0); g.translate(-pivot.x, 0, 0)
    const m = new T.Mesh(g, new T.MeshStandardMaterial({color: COLOR[part], metalness: .62, roughness: .36, side: T.DoubleSide}))
    m.add(new T.LineSegments(new T.EdgesGeometry(g, 28), ink)); world.add(m)
    parts.push({...p, mesh: m, pivot, spin: TURNS_IN(p) ? 1 : out ? -.25 : 0, go: travel(p, c), base: new T.Color(COLOR[part])})
  })
  world.position.set(-98, 9, 10) // centre of the closed box
  const rig = new T.Group(); S.add(rig); rig.add(world)
  const hot = new T.Color(ACCENT)
  let w = 1, h = 1
  return {
    parts,
    size(width, height, ratio = Math.min(2, devicePixelRatio)) { w = width; h = height; R.setPixelRatio(ratio); R.setSize(w, h, false); C.aspect = w / h },
    // open, inner, glow: 0..1. turn: input shaft angle. x, y: shift of the model in screen halves.
    draw({open = 0, inner = 0, turn = 0, yaw = .6, pitch = .42, dist = 1150, x = 0, y = 0, hot: list = [], glow = 0}) {
      for (const p of parts) {
        const [a, b] = p.go
        p.mesh.position.set(p.pivot.x + a[0] * open + b[0] * inner, a[1] * open + b[1] * inner, a[2] * open + b[2] * inner)
        p.mesh.rotation.z = p.spin * turn
        const k = list.includes(p.part) ? glow : 0
        p.mesh.material.color.copy(p.base).lerp(hot, k); p.mesh.material.metalness = .62 - .4 * k
      }
      C.position.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)).multiplyScalar(dist); C.lookAt(0, 0, 0)
      C.setViewOffset(w, h, -x * w / 2, y * h / 2, w, h); C.updateProjectionMatrix()
      R.render(S, C)
    },
  }
}
