import React, { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import * as THREE from "three";

const NODE_COUNT = 54;

const NetworkGraphMesh: React.FC = () => {
  const groupRef = useRef<THREE.Group>(null);

  const { positions, linePositions, colors } = useMemo(() => {
    const pos = new Float32Array(NODE_COUNT * 3);
    const col = new Float32Array(NODE_COUNT * 3);
    const pts: THREE.Vector3[] = [];

    for (let i = 0; i < NODE_COUNT; i++) {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / NODE_COUNT);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      const r = 2.45 + (i % 4) * 0.28;
      const x = r * Math.sin(phi) * Math.cos(theta);
      const y = r * Math.sin(phi) * Math.sin(theta) * 0.85;
      const z = r * Math.cos(phi);
      pos[i * 3] = x;
      pos[i * 3 + 1] = y;
      pos[i * 3 + 2] = z;
      pts.push(new THREE.Vector3(x, y, z));

      const isAccent = i % 7 === 0;
      const c = new THREE.Color(isAccent ? "#7C5CFF" : i % 11 === 0 ? "#EF4444" : "#00D4FF");
      col[i * 3] = c.r;
      col[i * 3 + 1] = c.g;
      col[i * 3 + 2] = c.b;
    }

    const lineCoords: number[] = [];
    for (let i = 0; i < pts.length; i++) {
      for (let j = i + 1; j < pts.length; j++) {
        if (pts[i].distanceTo(pts[j]) < 1.75) {
          lineCoords.push(pts[i].x, pts[i].y, pts[i].z, pts[j].x, pts[j].y, pts[j].z);
        }
      }
    }

    return {
      positions: pos,
      linePositions: new Float32Array(lineCoords),
      colors: col,
    };
  }, []);

  useFrame((_, delta) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += delta * 0.14;
      groupRef.current.rotation.x += delta * 0.03;
    }
  });

  return (
    <group ref={groupRef}>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" count={NODE_COUNT} array={positions} itemSize={3} />
          <bufferAttribute attach="attributes-color" count={NODE_COUNT} array={colors} itemSize={3} />
        </bufferGeometry>
        <pointsMaterial size={0.14} vertexColors transparent opacity={0.95} sizeAttenuation />
      </points>
      <lineSegments>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            count={linePositions.length / 3}
            array={linePositions}
            itemSize={3}
          />
        </bufferGeometry>
        <lineBasicMaterial color="#00D4FF" transparent opacity={0.22} />
      </lineSegments>
    </group>
  );
};

export const HeroNetworkScene: React.FC = () => {
  return (
    <div className="w-full h-full min-h-[380px]">
      <Canvas camera={{ position: [0, 0, 6.2], fov: 48 }} dpr={[1, 1.5]}>
        <ambientLight intensity={0.6} />
        <NetworkGraphMesh />
      </Canvas>
    </div>
  );
};
