import React, { Component, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { dashboardPose, introPose } from './cinematics.js';

const PALETTE = { ice: '#fffaf0', cyan: '#88ff38', blue: '#ffce5d', violet: '#ffd573', pink: '#ffcd57', orange: '#ff6d77' };
const SPECTRUM = ['#90ff46', '#ffd36c', '#ffd063', '#ff6a74', '#ff707a', '#90ff46'];

function Environment() {
  const { gl, scene } = useThree();
  useEffect(() => {
    const generator = new THREE.PMREMGenerator(gl);
    const room = new RoomEnvironment();
    const environment = generator.fromScene(room, 0.06);
    scene.environment = environment.texture;
    return () => {
      scene.environment = null;
      environment.dispose();
      room.dispose();
      generator.dispose();
    };
  }, [gl, scene]);
  return null;
}

function createShield() {
  const shape = new THREE.Shape();
  shape.moveTo(0, 1.6);
  shape.bezierCurveTo(0.42, 1.57, 0.88, 1.35, 1.23, 1.19);
  shape.lineTo(1.16, -0.19);
  shape.bezierCurveTo(1.1, -0.78, 0.61, -1.29, 0, -1.65);
  shape.bezierCurveTo(-0.61, -1.29, -1.1, -0.78, -1.16, -0.19);
  shape.lineTo(-1.23, 1.19);
  shape.bezierCurveTo(-0.88, 1.35, -0.42, 1.57, 0, 1.6);
  return shape;
}

function Emblem() {
  return <group position={[0, 0.05, 0.34]}>
    <mesh position={[-0.32, 0, 0]}><boxGeometry args={[0.13, 0.87, 0.075]} /><meshStandardMaterial color={PALETTE.ice} emissive={PALETTE.cyan} emissiveIntensity={0.55} metalness={0.5} roughness={0.19} /></mesh>
    <mesh position={[0.32, 0, 0]}><boxGeometry args={[0.13, 0.87, 0.075]} /><meshStandardMaterial color={PALETTE.ice} emissive={PALETTE.cyan} emissiveIntensity={0.55} metalness={0.5} roughness={0.19} /></mesh>
    <mesh rotation={[0, 0, 0.65]}><boxGeometry args={[0.13, 1.05, 0.075]} /><meshStandardMaterial color={PALETTE.ice} emissive={PALETTE.cyan} emissiveIntensity={0.55} metalness={0.5} roughness={0.19} /></mesh>
    <mesh position={[0, -0.73, -0.01]}><boxGeometry args={[0.48, 0.022, 0.032]} /><meshBasicMaterial color={PALETTE.cyan} /></mesh>
    <mesh position={[0, -0.83, -0.01]}><boxGeometry args={[0.23, 0.013, 0.032]} /><meshBasicMaterial color={PALETTE.blue} /></mesh>
  </group>;
}

function Shield({ quality }) {
  const shape = useMemo(createShield, []);
  const body = useMemo(() => new THREE.ExtrudeGeometry(shape, { depth: 0.22, bevelEnabled: true, bevelSegments: 4, steps: 1, bevelSize: 0.055, bevelThickness: 0.06, curveSegments: quality === 'cinematic' ? 30 : 20 }), [shape, quality]);
  const face = useMemo(() => new THREE.ShapeGeometry(shape, 32), [shape]);
  const border = useMemo(() => new THREE.BufferGeometry().setFromPoints(shape.getPoints(80).map(point => new THREE.Vector3(point.x, point.y, 0.3))), [shape]);
  useEffect(() => () => body.dispose(), [body]);
  useEffect(() => () => { face.dispose(); border.dispose(); }, [face, border]);
  return <group rotation={[0, -0.12, -0.06]}>
    <mesh geometry={body}><meshPhysicalMaterial color="#f9dea0" metalness={0.92} roughness={0.14} clearcoat={1} clearcoatRoughness={0.06} iridescence={1} iridescenceIOR={1.65} iridescenceThicknessRange={[120, 480]} envMapIntensity={2} /></mesh>
    <mesh geometry={face} position={[0, 0, 0.288]} scale={0.94}><meshPhysicalMaterial color="#6f5821" metalness={0.68} roughness={0.18} clearcoat={1} clearcoatRoughness={0.07} iridescence={0.8} iridescenceThicknessRange={[180, 460]} envMapIntensity={1.4} /></mesh>
    <lineLoop geometry={border}><lineBasicMaterial color={PALETTE.cyan} transparent opacity={0.85} /></lineLoop>
    <lineLoop geometry={border} scale={0.86} position={[0, 0, 0.014]}><lineBasicMaterial color={PALETTE.pink} transparent opacity={0.72} /></lineLoop>
    <Emblem />
    {[[-0.98, 0.92], [0.98, 0.92], [-0.85, -0.34], [0.85, -0.34]].map(([x, y], i) => <mesh key={i} position={[x, y, 0.325]}><sphereGeometry args={[0.024, 8, 8]} /><meshBasicMaterial color={i % 2 ? PALETTE.violet : PALETTE.cyan} /></mesh>)}
  </group>;
}

function OrbitRing({ radius, rotation, color, speed, motion, variant, segments = 144 }) {
  const ref = useRef();
  const outer = useRef();
  useFrame((_, dt) => {
    const m = motion.current;
    if (ref.current && m.quality !== 'still') ref.current.rotation.z += Math.min(dt, 0.04) * speed * (1 + (m.exit || 0) * 6);
    if (outer.current) outer.current.scale.setScalar(1 + (m.quality === 'still' ? 0 : (m.spread || 0)) * 0.24);
  });
  return <group ref={outer} rotation={rotation}>
    <mesh><torusGeometry args={[radius, 0.014, 5, segments]} /><meshBasicMaterial color={color} transparent opacity={0.32} /></mesh>
    <group ref={ref}>
      <mesh><torusGeometry args={[radius, 0.032, 7, segments, Math.PI * 0.7]} /><meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.9} metalness={0.25} roughness={0.25} /></mesh>
      <mesh rotation={[0, 0, Math.PI]}><torusGeometry args={[radius, 0.008, 5, segments, Math.PI * 0.27]} /><meshBasicMaterial color={color} transparent opacity={0.45} /></mesh>
      <mesh position={[radius, 0, 0]}><sphereGeometry args={[variant === 'intro' ? 0.054 : 0.043, 16, 12]} /><meshBasicMaterial color={color} /></mesh>
      <mesh position={[-radius, 0, 0]} rotation={[0.4, 0.4, 0.4]}><octahedronGeometry args={[0.055]} /><meshStandardMaterial color={PALETTE.ice} metalness={0.75} roughness={0.18} /></mesh>
    </group>
  </group>;
}

function Shards({ motion, variant }) {
  const group = useRef();
  useFrame((state, dt) => {
    if (!group.current || motion.current.quality === 'still') return;
    const t = state.clock.elapsedTime;
    group.current.rotation.y += Math.min(dt, 0.04) * 0.055;
    group.current.children.forEach((child, i) => {
      child.rotation.y = t * (0.15 + i * 0.013);
      child.rotation.x = t * 0.11 + i;
      const angle = i * 2.39996;
      const radius = 2.55 + (i % 3) * 0.37 + (motion.current.spread || 0) * 0.95;
      child.position.set(Math.cos(angle) * radius, Math.sin(angle) * radius * 0.77 + Math.sin(t * 0.7 + i) * 0.12, Math.sin(i * 4) * 0.8 - 0.3);
    });
  });
  return <group ref={group}>
    {Array.from({ length: variant === 'intro' ? 10 : 6 }, (_, i) => {
      const angle = i * 2.39996;
      const radius = 2.55 + (i % 3) * 0.37;
      return <mesh key={i} position={[Math.cos(angle) * radius, Math.sin(angle) * radius * 0.73, Math.sin(i * 4) * 0.55 - 0.35]} rotation={[i, i * 0.4, i * 0.3]}>
        {i % 3 === 0 ? <octahedronGeometry args={[0.23, 0]} /> : <boxGeometry args={[0.18 + (i % 2) * 0.16, 0.18 + (i % 3) * 0.08, 0.16]} />}
        <meshPhysicalMaterial color={SPECTRUM[i % 5]} metalness={0.68} roughness={0.13} clearcoat={1} iridescence={0.8} emissive={SPECTRUM[i % 5]} emissiveIntensity={0.12} />
      </mesh>;
    })}
  </group>;
}

function Dust({ quality, motion }) {
  const ref = useRef();
  const { positions, colors } = useMemo(() => {
    const count = quality === 'cinematic' ? 760 : 280;
    const values = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const color = new THREE.Color();
    let seed = 12;
    const random = () => { seed = (1664525 * seed + 1013904223) >>> 0; return seed / 4294967296; };
    for (let i = 0; i < count; i++) {
      values[i * 3] = (random() - 0.5) * 18;
      values[i * 3 + 1] = (random() - 0.5) * 13;
      values[i * 3 + 2] = -1 - random() * 18;
      color.set(SPECTRUM[i % 5]); color.toArray(colors, i * 3);
    }
    return { positions: values, colors };
  }, [quality]);
  useFrame((_, dt) => { if (ref.current && motion.current.quality !== 'still') ref.current.rotation.z += Math.min(dt, 0.04) * 0.006; });
  return <points ref={ref}>
    <bufferGeometry><bufferAttribute attach="attributes-position" args={[positions, 3]} /><bufferAttribute attach="attributes-color" args={[colors, 3]} /></bufferGeometry>
    <pointsMaterial size={0.026} vertexColors transparent opacity={0.7} sizeAttenuation depthWrite={false} />
  </points>;
}

function SpectrumRibbon({ motion, quality }) {
  const ref = useRef();
  const geometry = useMemo(() => {
    const segments = quality === 'cinematic' ? 210 : 140;
    const points = Array.from({ length: 101 }, (_, i) => {
      const angle = i / 100 * Math.PI * 2;
      const radius = 2.5 + Math.sin(angle * 3) * 0.15;
      return new THREE.Vector3(Math.cos(angle) * radius, Math.sin(angle) * radius * 0.78, Math.sin(angle * 2) * 0.9);
    });
    const curve = new THREE.CatmullRomCurve3(points);
    const tube = new THREE.TubeGeometry(curve, segments, 0.042, 7, true);
    const colors = new Float32Array(tube.attributes.position.count * 3);
    const palette = SPECTRUM.map(color => new THREE.Color(color));
    const color = new THREE.Color();
    for (let i = 0; i < tube.attributes.position.count; i++) {
      const value = Math.floor(i / 8) / segments * 5;
      const index = Math.min(4, Math.floor(value));
      color.copy(palette[index]).lerp(palette[index + 1], value - index).toArray(colors, i * 3);
    }
    tube.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return tube;
  }, [quality]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  useFrame((state, dt) => {
    if (!ref.current || motion.current.quality === 'still') return;
    ref.current.rotation.z += Math.min(dt, 0.04) * (0.06 + (motion.current.exit || 0) * 0.8);
    ref.current.rotation.y = Math.sin(state.clock.elapsedTime * 0.12) * 0.25;
    ref.current.scale.setScalar(1 + (motion.current.spread || 0) * 0.15);
  });
  return <mesh ref={ref} geometry={geometry} rotation={[0.4, 0.2, -0.4]}><meshStandardMaterial vertexColors metalness={0.45} roughness={0.25} emissive="#ffffff" emissiveIntensity={0.12} /></mesh>;
}

function PortalTunnel({ motion, variant }) {
  const ref = useRef();
  const count = variant === 'intro' ? 10 : 4;
  useFrame((state, dt) => {
    if (!ref.current || motion.current.quality === 'still') return;
    ref.current.children.forEach((child, i) => {
      child.rotation.z += Math.min(dt, 0.04) * (i % 2 ? -1 : 1) * (0.025 + (motion.current.exit || 0) * 0.3);
      child.position.x = Math.sin(state.clock.elapsedTime * 0.11 + i * 0.4) * 0.13;
    });
  });
  return <group ref={ref}>
    {Array.from({ length: count }, (_, i) => <group key={i} position={[0, 0, -1.8 - i * 2.4]} rotation={[0, 0, i * 0.22]}>
      <mesh><torusGeometry args={[3.65 + i * 0.045, i % 3 === 0 ? 0.031 : 0.018, 5, i % 3 === 0 ? 6 : 100]} /><meshBasicMaterial color={SPECTRUM[i % 5]} transparent opacity={0.5 - i * 0.027} /></mesh>
      <mesh rotation={[0, 0, i * 0.7]}><torusGeometry args={[3.66 + i * 0.045, 0.07, 5, 60, Math.PI * 0.12]} /><meshBasicMaterial color={SPECTRUM[(i + 2) % 5]} transparent opacity={0.7} /></mesh>
    </group>)}
  </group>;
}

function WarpStreaks({ motion, quality }) {
  const material = useRef();
  const ref = useRef();
  const { positions, colors } = useMemo(() => {
    const count = quality === 'cinematic' ? 100 : 50;
    const positions = new Float32Array(count * 6);
    const colors = new Float32Array(count * 6);
    const color = new THREE.Color();
    for (let i = 0; i < count; i++) {
      const angle = i * 2.39996;
      const radius = 3 + (i % 13) * 0.52;
      const x = Math.cos(angle) * radius, y = Math.sin(angle) * radius;
      const z = 3 - (i % 17) * 1.8;
      positions.set([x, y, z, x, y, z - 1.3 - (i % 3) * 0.8], i * 6);
      color.set(SPECTRUM[i % 5]).toArray(colors, i * 6);
      color.toArray(colors, i * 6 + 3);
    }
    return { positions, colors };
  }, [quality]);
  useFrame(() => {
    const travel = motion.current.quality === 'still' ? 0 : (motion.current.exit || 0);
    if (material.current) material.current.opacity = travel * 0.72;
    if (ref.current) ref.current.position.z = travel * 7;
  });
  return <lineSegments ref={ref}>
    <bufferGeometry><bufferAttribute attach="attributes-position" args={[positions, 3]} /><bufferAttribute attach="attributes-color" args={[colors, 3]} /></bufferGeometry>
    <lineBasicMaterial ref={material} vertexColors transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} />
  </lineSegments>;
}

const glowVertex = `varying vec2 vUv; void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}`;
const glowFragment = `varying vec2 vUv; uniform vec3 color; uniform float strength;
void main(){float d=length(vUv-0.5)*2.0;float a=pow(max(0.0,1.0-d),3.1)*strength;gl_FragColor=vec4(color,a);}`;
function Halo({ color, position, scale, strength = 0.45 }) {
  const uniforms = useMemo(() => ({ color: { value: new THREE.Color(color) }, strength: { value: strength } }), [color, strength]);
  return <mesh position={position} scale={scale} renderOrder={-1}>
    <planeGeometry args={[1, 1]} />
    <shaderMaterial vertexShader={glowVertex} fragmentShader={glowFragment} uniforms={uniforms} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
  </mesh>;
}

function SecurityCore({ variant, quality, motion }) {
  const root = useRef();
  const { camera, size } = useThree();
  const born = useRef(null);
  useFrame((state, delta) => {
    if (born.current === null) born.current = state.clock.elapsedTime;
    const t = state.clock.elapsedTime;
    const age = t - born.current;
    const m = motion.current;
    const reduced = quality === 'still';
    const intro = variant === 'intro';
    const pose = intro
      ? introPose({ progress: m.introProgress || 0, arrival: age / 2.3, exit: m.exit || 0, narrow: size.width / size.height < 0.9, reduced })
      : dashboardPose(m.heroProgress || 0, reduced);
    m.spread = pose.spread;
    const damp = Math.min(delta, 0.05);
    const pointer = reduced ? { x: 0, y: 0 } : m.pointer;
    if (root.current) {
      root.current.scale.setScalar(pose.scale);
      root.current.rotation.y = THREE.MathUtils.damp(root.current.rotation.y, pose.rotationY + pointer.x * 0.16 + (reduced ? 0 : Math.sin(t * 0.3) * 0.08), 5, damp);
      root.current.rotation.x = THREE.MathUtils.damp(root.current.rotation.x, pose.rotationX - pointer.y * 0.1, 5, damp);
      root.current.rotation.z = THREE.MathUtils.damp(root.current.rotation.z, pose.rotationZ, 5, damp);
      root.current.position.y = reduced ? 0 : Math.sin(t * 0.7) * 0.08;
      root.current.position.x = intro ? -(pose.travel || 0) * 2.2 : 0;
    }
    const distance = pose.distance;
    camera.position.z = reduced ? distance : THREE.MathUtils.damp(camera.position.z, distance, intro && m.exit ? 12 : 6, damp);
    camera.position.x = reduced ? 0 : THREE.MathUtils.damp(camera.position.x, (pose.cameraX || 0) + pointer.x * 0.22, 4, damp);
    camera.position.y = reduced ? 0 : THREE.MathUtils.damp(camera.position.y, (pose.cameraY || 0) - pointer.y * 0.14, 4, damp);
    const fov = pose.fov || 43;
    if (Math.abs(camera.fov - fov) > 0.01) { camera.fov = fov; camera.updateProjectionMatrix(); }
  });
  return <>
    <ambientLight intensity={1.1} />
    <directionalLight position={[3, 4, 5]} intensity={3.2} color="#ffedc4" />
    <directionalLight position={[-4, 1, 3]} intensity={4} color="#ffda82" />
    <pointLight position={[0, -2, 2]} intensity={24} color={PALETTE.cyan} distance={12} decay={2} />
    <pointLight position={[3, 0, 1]} intensity={22} color={PALETTE.orange} distance={12} decay={2} />
    <Environment />
    <Halo color="#f7b51d" position={[1.4, 1, -3]} scale={[11, 10, 1]} strength={0.65} />
    <Halo color="#62e10e" position={[-1.8, -1.3, -2]} scale={[8, 7, 1]} strength={0.5} />
    <Halo color="#ed5c66" position={[1.7, -0.5, -2.5]} scale={[7, 8, 1]} strength={0.4} />
    <PortalTunnel motion={motion} variant={variant} />
    <group ref={root}>
      <Shield quality={quality} />
      <SpectrumRibbon motion={motion} quality={quality} />
      <OrbitRing radius={2.12} rotation={[0.94, 0.24, -0.4]} color={PALETTE.cyan} speed={0.19} motion={motion} variant={variant} />
      <OrbitRing radius={2.43} rotation={[1.46, -0.38, 0.45]} color={PALETTE.pink} speed={-0.12} motion={motion} variant={variant} />
      <OrbitRing radius={2.72} rotation={[0.38, 0.81, -0.7]} color={PALETTE.orange} speed={0.075} motion={motion} variant={variant} segments={quality === 'cinematic' ? 160 : 100} />
      <Shards motion={motion} variant={variant} />
    </group>
    <Dust quality={quality} motion={motion} />
    {variant === 'intro' && <WarpStreaks motion={motion} quality={quality} />}
  </>;
}

class SceneBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onFallback?.(); }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

export function supportsWebGL() {
  try {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl2', { failIfMajorPerformanceCaveat: true });
    if (!gl) return false;
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return true;
  } catch { return false; }
}

export function FallbackCore() {
  return <div className="core-fallback" aria-hidden="true"><div className="fallback-portal portal-one" /><div className="fallback-portal portal-two" /><div className="fallback-ring ring-a" /><div className="fallback-ring ring-b" /><div className="fallback-ring ring-c" /><div className="fallback-shield"><span>N</span><i /></div><div className="fallback-halo" /></div>;
}

export function CoreScene({ variant = 'dashboard', quality, motion, active, webgl, onFallback }) {
  const container = useRef();
  const [visible, setVisible] = useState(variant === 'intro');
  const [pageVisible, setPageVisible] = useState(!document.hidden);
  useEffect(() => {
    const target = container.current;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.02 });
    if (target) observer.observe(target);
    const onVisibility = () => setPageVisible(!document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => { observer.disconnect(); document.removeEventListener('visibilitychange', onVisibility); };
  }, []);
  const animate = active && visible && pageVisible && quality !== 'still';
  return <div ref={container} className={'core-scene core-scene-' + variant} aria-hidden="true">
    {!webgl ? <FallbackCore /> : <SceneBoundary fallback={<FallbackCore />} onFallback={onFallback}>
      <Canvas key={variant} dpr={quality === 'cinematic' ? [1, 1.5] : 1} frameloop={animate ? 'always' : 'demand'} camera={{ position: [0, 0, variant === 'intro' ? (quality === 'still' ? 11 : 3.2) : 8.8], fov: 43, near: 0.08, far: 80 }} gl={{ antialias: true, alpha: true, powerPreference: quality === 'cinematic' ? 'high-performance' : 'low-power', preserveDrawingBuffer: false }} onCreated={({ gl }) => { gl.setClearColor('#0e110c', 0); gl.toneMapping = THREE.ACESFilmicToneMapping; gl.toneMappingExposure = 1.2; gl.domElement.addEventListener('webglcontextlost', event => { event.preventDefault(); onFallback?.(); }); }} fallback={<FallbackCore />}>
        <SecurityCore variant={variant} quality={quality} motion={motion} />
      </Canvas>
    </SceneBoundary>}
  </div>;
}
