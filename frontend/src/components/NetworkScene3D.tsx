import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

interface Props {
  className?: string;
  compact?: boolean;
}

/**
 * Interactive Three.js 3D spatial-temporal Lost & Found graph visualization.
 * Renders report, location, and candidate-match nodes with smooth pointer parallax
 * and falls back gracefully when WebGL is unavailable (e.g. headless jsdom tests).
 */
export function NetworkScene3D({ className = "", compact = false }: Props) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [webglReady, setWebglReady] = useState(true);

  useEffect(() => {
    const container = hostRef.current;
    if (!container) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    } catch {
      setWebglReady(false);
      return;
    }

    const width = container.clientWidth || 440;
    const height = container.clientHeight || (compact ? 240 : 360);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
    camera.position.set(0, 0.4, compact ? 7.6 : 6.8);

    const root = new THREE.Group();
    scene.add(root);

    // Subtle wireframe icosahedron core representing the shared campus event space
    const coreGeo = new THREE.IcosahedronGeometry(1.55, 1);
    const coreWire = new THREE.EdgesGeometry(coreGeo);
    const coreMat = new THREE.LineBasicMaterial({ color: 0xd4d4d8, transparent: true, opacity: 0.85 });
    const coreMesh = new THREE.LineSegments(coreWire, coreMat);
    root.add(coreMesh);

    // Subtle orbital ring
    const ringGeo = new THREE.RingGeometry(2.35, 2.37, 72);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xe4e4e7,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.9,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.PI / 2.4;
    ring.rotation.y = 0.25;
    root.add(ring);

    // Node definitions: Lost (amber), Found (cobalt), Location/Event (charcoal), Verified Match (emerald)
    const nodeSpecs: { pos: [number, number, number]; color: number; size: number }[] = [
      { pos: [0, 0, 0], color: 0x09090b, size: 0.17 },
      { pos: [-1.85, 0.75, 0.55], color: 0xd97706, size: 0.13 },
      { pos: [1.75, 0.65, -0.4], color: 0x1d4ed8, size: 0.14 },
      { pos: [1.3, -0.95, 0.85], color: 0x059669, size: 0.14 },
      { pos: [-1.35, -0.9, -0.6], color: 0x1d4ed8, size: 0.12 },
      { pos: [0.25, 1.55, -0.75], color: 0x52525b, size: 0.11 },
      { pos: [-0.4, -1.5, 0.7], color: 0xd97706, size: 0.11 },
      { pos: [2.1, -0.15, 0.35], color: 0x52525b, size: 0.1 },
      { pos: [-2.05, -0.1, -0.3], color: 0x059669, size: 0.11 },
      { pos: [0.55, 0.35, 1.65], color: 0x1d4ed8, size: 0.12 },
    ];

    const sphereGeo = new THREE.SphereGeometry(1, 20, 20);
    const nodeMeshes: { mesh: THREE.Mesh; base: THREE.Vector3; phase: number }[] = [];
    const nodeMaterials: THREE.Material[] = [];

    nodeSpecs.forEach((spec, idx) => {
      const mat = new THREE.MeshBasicMaterial({ color: spec.color });
      nodeMaterials.push(mat);
      const mesh = new THREE.Mesh(sphereGeo, mat);
      mesh.scale.setScalar(spec.size);
      const base = new THREE.Vector3(...spec.pos);
      mesh.position.copy(base);
      root.add(mesh);
      nodeMeshes.push({ mesh, base, phase: idx * 0.7 });
    });

    // Graph edges connecting lost <-> location/event <-> found candidates
    const edgeIndices: [number, number][] = [
      [0, 1], [0, 2], [0, 3], [0, 4], [0, 5], [0, 6], [0, 9],
      [1, 5], [1, 8], [2, 3], [2, 7], [2, 9], [3, 6], [4, 8], [4, 6], [5, 2],
    ];
    const edgePositions = new Float32Array(edgeIndices.length * 6);
    const edgeGeo = new THREE.BufferGeometry();
    edgeGeo.setAttribute("position", new THREE.BufferAttribute(edgePositions, 3));
    const edgeMat = new THREE.LineBasicMaterial({ color: 0x94a3b8, transparent: true, opacity: 0.55 });
    const edgeLines = new THREE.LineSegments(edgeGeo, edgeMat);
    root.add(edgeLines);

    // Highlighted verified-match link (lost -> found -> verified)
    const matchPositions = new Float32Array(12);
    const matchGeo = new THREE.BufferGeometry();
    matchGeo.setAttribute("position", new THREE.BufferAttribute(matchPositions, 3));
    const matchMat = new THREE.LineBasicMaterial({ color: 0x1d4ed8, transparent: true, opacity: 0.9 });
    const matchLines = new THREE.LineSegments(matchGeo, matchMat);
    root.add(matchLines);

    let targetRotX = 0.18;
    let targetRotY = 0;
    let pointerOffsetX = 0;
    let pointerOffsetY = 0;

    const onPointerMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      const ny = ((e.clientY - rect.top) / rect.height) * 2 - 1;
      pointerOffsetX = nx * 0.45;
      pointerOffsetY = ny * 0.3;
    };

    const onPointerLeave = () => {
      pointerOffsetX = 0;
      pointerOffsetY = 0;
    };

    container.addEventListener("pointermove", onPointerMove);
    container.addEventListener("pointerleave", onPointerLeave);

    const resizeObserver = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (!entry) return;
      const w = Math.max(1, entry.contentRect.width);
      const h = Math.max(1, entry.contentRect.height);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    resizeObserver.observe(container);

    let rafId = 0;
    let isVisible = true;
    const prefersReducedMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const clock = new THREE.Clock();

    const updatePositions = (t: number) => {
      targetRotY = t * 0.18 + pointerOffsetX;
      targetRotX = 0.18 + pointerOffsetY;

      root.rotation.y += (targetRotY - root.rotation.y) * 0.06;
      root.rotation.x += (targetRotX - root.rotation.x) * 0.06;

      nodeMeshes.forEach((n, idx) => {
        if (idx === 0) return;
        n.mesh.position.x = n.base.x + Math.sin(t * 0.9 + n.phase) * 0.04;
        n.mesh.position.y = n.base.y + Math.cos(t * 0.8 + n.phase) * 0.05;
      });

      const posAttr = edgeGeo.getAttribute("position") as THREE.BufferAttribute;
      edgeIndices.forEach(([a, b], i) => {
        const pa = nodeMeshes[a].mesh.position;
        const pb = nodeMeshes[b].mesh.position;
        posAttr.setXYZ(i * 2, pa.x, pa.y, pa.z);
        posAttr.setXYZ(i * 2 + 1, pb.x, pb.y, pb.z);
      });
      posAttr.needsUpdate = true;

      const mAttr = matchGeo.getAttribute("position") as THREE.BufferAttribute;
      const p1 = nodeMeshes[1].mesh.position;
      const p2 = nodeMeshes[2].mesh.position;
      const p3 = nodeMeshes[3].mesh.position;
      mAttr.setXYZ(0, p1.x, p1.y, p1.z);
      mAttr.setXYZ(1, p2.x, p2.y, p2.z);
      mAttr.setXYZ(2, p2.x, p2.y, p2.z);
      mAttr.setXYZ(3, p3.x, p3.y, p3.z);
      mAttr.needsUpdate = true;

      renderer.render(scene, camera);
    };

    const animate = () => {
      if (isVisible && document.visibilityState !== "hidden") {
        updatePositions(clock.getElapsedTime());
      }
      rafId = window.requestAnimationFrame(animate);
    };

    const io = typeof IntersectionObserver === "function"
      ? new IntersectionObserver((entries) => {
          isVisible = entries[0]?.isIntersecting ?? true;
        })
      : null;
    io?.observe(container);

    if (prefersReducedMotion) {
      updatePositions(0);
    } else {
      rafId = window.requestAnimationFrame(animate);
    }

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      io?.disconnect();
      resizeObserver.disconnect();
      container.removeEventListener("pointermove", onPointerMove);
      container.removeEventListener("pointerleave", onPointerLeave);
      coreGeo.dispose();
      coreWire.dispose();
      coreMat.dispose();
      ringGeo.dispose();
      ringMat.dispose();
      sphereGeo.dispose();
      nodeMaterials.forEach((m) => m.dispose());
      edgeGeo.dispose();
      edgeMat.dispose();
      matchGeo.dispose();
      matchMat.dispose();
      renderer.dispose();
    };
  }, [compact]);

  return (
    <div
      className={`relative overflow-hidden rounded-lg border border-line bg-surface bg-dot-grid ${className}`}
      aria-label="Interactive 3D investigation graph visualization"
    >
      <div className="flex items-center justify-between border-b border-line bg-surface/90 px-4 py-2.5 backdrop-blur-sm">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-emerald-600" />
          <span className="font-mono text-[11px] font-medium text-ink">Investigation Graph · 3D Topology</span>
        </div>
        <span className="text-[11px] text-ink-subtle">Move cursor to orbit</span>
      </div>

      {webglReady ? (
        <div ref={hostRef} className={compact ? "h-60 w-full cursor-grab active:cursor-grabbing" : "h-80 sm:h-96 w-full cursor-grab active:cursor-grabbing"} />
      ) : (
        <div className={`flex flex-col items-center justify-center p-6 text-center ${compact ? "h-60" : "h-80"}`}>
          <svg viewBox="0 0 200 120" className="h-28 w-44 text-ink-subtle" fill="none" aria-hidden="true">
            <line x1="40" y1="60" x2="100" y2="25" stroke="currentColor" strokeWidth="1.2" />
            <line x1="100" y1="25" x2="160" y2="55" stroke="#1D4ED8" strokeWidth="1.6" />
            <line x1="40" y1="60" x2="100" y2="95" stroke="currentColor" strokeWidth="1.2" />
            <line x1="100" y1="95" x2="160" y2="55" stroke="currentColor" strokeWidth="1.2" />
            <circle cx="40" cy="60" r="6" fill="#D97706" />
            <circle cx="100" cy="25" r="6" fill="#09090B" />
            <circle cx="160" cy="55" r="6" fill="#1D4ED8" />
            <circle cx="100" cy="95" r="6" fill="#059669" />
          </svg>
          <p className="mt-2 font-mono text-xs text-ink-muted">Report ↔ Location ↔ Candidate Graph</p>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line bg-surface/90 px-4 py-2 text-[11px] text-ink-muted">
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-amber-600" /> Lost report</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-accent" /> Found candidate</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-emerald-600" /> Verified match</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-ink" /> Location / event</span>
      </div>
    </div>
  );
}
