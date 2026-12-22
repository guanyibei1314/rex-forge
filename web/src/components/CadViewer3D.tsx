import React, { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { Eye, EyeOff, Layers, Play, Pause, Scissors, Waves } from 'lucide-react'
import type { CadPartManifest } from '../types'

interface Props {
  iterId: number
  parts: CadPartManifest[]
  streamlines?: Array<{ points_mm: number[][]; speed_m_s: number[] }>
}

export const CadViewer3D: React.FC<Props> = ({ iterId, parts, streamlines }) => {
  const mountRef = useRef<HTMLDivElement | null>(null)
  const [explode, setExplode] = useState(0)
  const [autoExplode, setAutoExplode] = useState(false)
  const [cutaway, setCutaway] = useState(false)
  const [showStreams, setShowStreams] = useState(true)
  const [hiddenParts, setHiddenParts] = useState<Record<string, boolean>>({})
  const [loadingCount, setLoadingCount] = useState(0)

  const partGroupsRef = useRef<Record<string, { group: THREE.Object3D; explodeX: number }>>({})
  const clipPlaneRef = useRef<THREE.Plane>(new THREE.Plane(new THREE.Vector3(0, -1, 0), 0))
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null)
  const streamGroupRef = useRef<THREE.Group | null>(null)

  useEffect(() => {
    const container = mountRef.current
    if (!container) return

    const scene = new THREE.Scene()
    scene.background = new THREE.Color('#070d19')

    const width = container.clientWidth || 800
    const height = container.clientHeight || 520

    const camera = new THREE.PerspectiveCamera(40, width / height, 1, 5000)
    camera.position.set(340, 260, 340)

    const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
    renderer.setSize(width, height)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.15
    renderer.localClippingEnabled = false
    rendererRef.current = renderer
    container.innerHTML = ''
    container.appendChild(renderer.domElement)

    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.target.set(50, 0, 0)
    controls.update()

    // Aerospace studio lighting
    scene.add(new THREE.AmbientLight(0xdbeafe, 0.7))
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.8)
    keyLight.position.set(300, 500, 350)
    scene.add(keyLight)
    const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.9)
    rimLight.position.set(-400, -150, -300)
    scene.add(rimLight)
    const fillLight = new THREE.DirectionalLight(0xfde68a, 0.5)
    fillLight.position.set(100, -300, 250)
    scene.add(fillLight)

    const grid = new THREE.GridHelper(700, 28, 0x1e293b, 0x0f172a)
    grid.position.y = -140
    scene.add(grid)

    const rootGroup = new THREE.Group()
    scene.add(rootGroup)
    partGroupsRef.current = {}

    const loader = new GLTFLoader()
    setLoadingCount(parts.length)

    parts.forEach((p) => {
      const url = `/api/iterations/${iterId}/cad/${p.name}.glb`
      loader.load(
        url,
        (gltf) => {
          const obj = gltf.scene
          obj.traverse((child) => {
            if ((child as THREE.Mesh).isMesh) {
              const mesh = child as THREE.Mesh
              const mat = mesh.material as THREE.MeshStandardMaterial
              if (mat) {
                mat.side = THREE.DoubleSide
                mat.clippingPlanes = [clipPlaneRef.current]
                mat.clipShadows = true
              }
            }
          })
          rootGroup.add(obj)
          partGroupsRef.current[p.name] = { group: obj, explodeX: p.explode_x_mm }
          setLoadingCount((c) => Math.max(0, c - 1))
        },
        undefined,
        () => setLoadingCount((c) => Math.max(0, c - 1)),
      )
    })

    // 3D OpenFOAM Injector Streamlines Overlay
    const sGroup = new THREE.Group()
    if (streamlines && streamlines.length > 0) {
      streamlines.forEach((sl) => {
        if (sl.points_mm.length < 2) return
        const pts = sl.points_mm.map((pt) => new THREE.Vector3(pt[0] - 45, pt[1], pt[2]))
        const geom = new THREE.BufferGeometry().setFromPoints(pts)
        const colors: number[] = []
        const maxSpd = Math.max(...sl.speed_m_s, 10)
        sl.speed_m_s.forEach((spd) => {
          const t = Math.min(1, spd / maxSpd)
          const col = new THREE.Color().setHSL(0.62 - t * 0.58, 0.95, 0.56)
          colors.push(col.r, col.g, col.b)
        })
        geom.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
        const mat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.9 })
        sGroup.add(new THREE.Line(geom, mat))
      })
    }
    rootGroup.add(sGroup)
    streamGroupRef.current = sGroup

    let animId = 0
    const animate = () => {
      animId = requestAnimationFrame(animate)
      controls.update()
      renderer.render(scene, camera)
    }
    animate()

    const onResize = () => {
      if (!container) return
      const w = container.clientWidth || 800
      const h = container.clientHeight || 520
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h)
    }
    window.addEventListener('resize', onResize)

    return () => {
      cancelAnimationFrame(animId)
      window.removeEventListener('resize', onResize)
      controls.dispose()
      renderer.dispose()
    }
  }, [iterId, parts, streamlines])

  // Apply explode offset + visibility + clipping plane live
  useEffect(() => {
    Object.entries(partGroupsRef.current).forEach(([name, entry]) => {
      entry.group.position.x = entry.explodeX * (explode / 100)
      entry.group.visible = !hiddenParts[name]
    })
  }, [explode, hiddenParts, loadingCount])

  useEffect(() => {
    if (rendererRef.current) {
      rendererRef.current.localClippingEnabled = cutaway
    }
  }, [cutaway])

  useEffect(() => {
    if (streamGroupRef.current) {
      streamGroupRef.current.visible = showStreams
    }
  }, [showStreams])

  // Auto-animate explode slider smoothly
  useEffect(() => {
    if (!autoExplode) return
    let t = 0
    const id = window.setInterval(() => {
      t += 0.06
      setExplode(Math.round(((Math.sin(t - Math.PI / 2) + 1) / 2) * 100))
    }, 35)
    return () => window.clearInterval(id)
  }, [autoExplode])

  const togglePart = (name: string) => {
    setHiddenParts((prev) => ({ ...prev, [name]: !prev[name] }))
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 border-b border-slate-800 bg-slate-900">
        <div className="flex items-center gap-2">
          <Layers className="w-4 h-4 text-sky-400" />
          <span className="text-sm font-semibold text-slate-100">
            Interactive 3D B-Rep CAD Assembly (build123d / GLB)
          </span>
          {loadingCount > 0 && (
            <span className="text-xs text-sky-400 animate-pulse">Loading {loadingCount} parts...</span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-950/80 px-3 py-1.5 rounded-lg border border-slate-800">
            <span className="text-xs text-slate-400">Explode</span>
            <input
              type="range"
              min={0}
              max={100}
              value={explode}
              onChange={(e) => {
                setAutoExplode(false)
                setExplode(Number(e.target.value))
              }}
              className="w-28 accent-sky-400"
            />
            <span className="text-xs font-mono text-sky-300 w-9 text-right">{explode}%</span>
            <button
              onClick={() => setAutoExplode((v) => !v)}
              className="p-1 rounded hover:bg-slate-800 text-slate-300"
              title="Animate exploded view"
            >
              {autoExplode ? <Pause className="w-3.5 h-3.5 text-amber-400" /> : <Play className="w-3.5 h-3.5 text-sky-400" />}
            </button>
          </div>

          <button
            onClick={() => setCutaway((v) => !v)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              cutaway
                ? 'bg-sky-500/20 border-sky-400 text-sky-200'
                : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700'
            }`}
          >
            <Scissors className="w-3.5 h-3.5" />
            Half Cutaway
          </button>

          {streamlines && streamlines.length > 0 && (
            <button
              onClick={() => setShowStreams((v) => !v)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                showStreams
                  ? 'bg-emerald-500/20 border-emerald-400 text-emerald-200'
                  : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700'
              }`}
            >
              <Waves className="w-3.5 h-3.5" />
              CFD Streamlines
            </button>
          )}
        </div>
      </div>

      <div ref={mountRef} className="w-full h-[480px] relative cursor-grab active:cursor-grabbing" />

      <div className="px-4 py-3 border-t border-slate-800 bg-slate-950/70 flex flex-wrap gap-2">
        {parts.map((p) => {
          const hidden = !!hiddenParts[p.name]
          return (
            <button
              key={p.name}
              onClick={() => togglePart(p.name)}
              className={`flex items-center gap-2 px-2.5 py-1 rounded-md text-xs border transition ${
                hidden
                  ? 'bg-slate-900/40 border-slate-800 text-slate-500 line-through'
                  : 'bg-slate-900 border-slate-700 text-slate-200 hover:border-sky-500/60'
              }`}
            >
              <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ backgroundColor: p.color }} />
              <span>{p.display_name}</span>
              <span className="text-[10px] font-mono text-slate-400">{p.mass_kg} kg</span>
              {hidden ? <EyeOff className="w-3 h-3" /> : <Eye className="w-3 h-3 text-slate-400" />}
            </button>
          )
        })}
      </div>
    </div>
  )
}
