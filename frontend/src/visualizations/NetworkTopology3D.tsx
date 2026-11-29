import React, { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { LiveFlowEvent } from "../contexts/AppContext";

export interface TopologyNodeMeta {
  ip: string;
  role: "SOURCE" | "DESTINATION" | "BOTH";
  flowCount: number;
  maliciousCount: number;
  lastCategory: string;
  severity: string;
  position: [number, number, number];
}

interface NetworkTopology3DProps {
  events: LiveFlowEvent[];
  selectedIp: string | null;
  onSelectNode: (node: TopologyNodeMeta) => void;
}

const TopologySceneContent: React.FC<NetworkTopology3DProps> = ({
  events,
  selectedIp,
  onSelectNode,
}) => {
  const groupRef = useRef<THREE.Group>(null);

  const { nodes, benignLinePositions, maliciousLinePositions } = useMemo(() => {
    const nodeMap = new Map<string, Omit<TopologyNodeMeta, "position">>();
    const edgeList: { from: string; to: string; malicious: boolean }[] = [];

    events.slice(0, 65).forEach((ev) => {
      const src = ev.source_ip || "Unknown-Src";
      const dst = ev.destination_ip || "Unknown-Dst";
      const isMal = ev.status === "MALICIOUS";

      const update = (ip: string, role: "SOURCE" | "DESTINATION") => {
        const cur = nodeMap.get(ip);
        if (!cur) {
          nodeMap.set(ip, {
            ip,
            role,
            flowCount: 1,
            maliciousCount: isMal ? 1 : 0,
            lastCategory: ev.prediction,
            severity: ev.severity,
          });
        } else {
          cur.flowCount += 1;
          if (isMal) {
            cur.maliciousCount += 1;
            cur.lastCategory = ev.prediction;
            cur.severity = ev.severity;
          }
          if (cur.role !== role) cur.role = "BOTH";
        }
      };

      update(src, "SOURCE");
      update(dst, "DESTINATION");
      edgeList.push({ from: src, to: dst, malicious: isMal });
    });

    const entries = Array.from(nodeMap.values()).slice(0, 32);
    const positioned = new Map<string, TopologyNodeMeta>();
    entries.forEach((n, idx) => {
      const angle = (idx / Math.max(1, entries.length)) * Math.PI * 2;
      const radius = n.role === "DESTINATION" ? 1.6 : 3.4 + (idx % 3) * 0.45;
      const y = ((idx % 5) - 2) * 0.55;
      positioned.set(n.ip, {
        ...n,
        position: [Math.cos(angle) * radius, y, Math.sin(angle) * radius],
      });
    });

    const benignCoords: number[] = [];
    const malCoords: number[] = [];
    edgeList
      .filter((e) => positioned.has(e.from) && positioned.has(e.to))
      .slice(0, 60)
      .forEach((e) => {
        const a = positioned.get(e.from)!.position;
        const b = positioned.get(e.to)!.position;
        const target = e.malicious ? malCoords : benignCoords;
        target.push(a[0], a[1], a[2], b[0], b[1], b[2]);
      });

    return {
      nodes: Array.from(positioned.values()),
      benignLinePositions: new Float32Array(benignCoords),
      maliciousLinePositions: new Float32Array(malCoords),
    };
  }, [events]);

  useFrame((_, delta) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += delta * 0.05;
    }
  });

  return (
    <group ref={groupRef}>
      {benignLinePositions.length > 0 && (
        <lineSegments>
          <bufferGeometry>
            <bufferAttribute
              attach="attributes-position"
              count={benignLinePositions.length / 3}
              array={benignLinePositions}
              itemSize={3}
            />
          </bufferGeometry>
          <lineBasicMaterial color="#00D4FF" transparent opacity={0.28} />
        </lineSegments>
      )}
      {maliciousLinePositions.length > 0 && (
        <lineSegments>
          <bufferGeometry>
            <bufferAttribute
              attach="attributes-position"
              count={maliciousLinePositions.length / 3}
              array={maliciousLinePositions}
              itemSize={3}
            />
          </bufferGeometry>
          <lineBasicMaterial color="#EF4444" transparent opacity={0.72} />
        </lineSegments>
      )}

      {nodes.map((node) => {
        const isSelected = selectedIp === node.ip;
        const color =
          node.maliciousCount > 0
            ? node.severity === "CRITICAL"
              ? "#EF4444"
              : "#F59E0B"
            : node.role === "DESTINATION"
            ? "#7C5CFF"
            : "#00D4FF";
        const scale = isSelected ? 0.28 : Math.min(0.24, 0.12 + node.flowCount * 0.01);

        return (
          <mesh
            key={node.ip}
            position={node.position}
            onClick={(e) => {
              e.stopPropagation();
              onSelectNode(node);
            }}
          >
            <sphereGeometry args={[scale, 16, 16]} />
            <meshStandardMaterial
              color={color}
              emissive={color}
              emissiveIntensity={isSelected ? 1.2 : 0.5}
              roughness={0.3}
            />
          </mesh>
        );
      })}
    </group>
  );
};

export const NetworkTopology3D: React.FC<NetworkTopology3DProps> = (props) => {
  return (
    <div className="w-full h-[420px] rounded-xl overflow-hidden bg-[#070B14] border border-[#1E2D4A]">
      <Canvas camera={{ position: [0, 3.8, 7.5], fov: 46 }} dpr={[1, 1.5]}>
        <ambientLight intensity={0.75} />
        <pointLight position={[6, 8, 6]} intensity={1.2} color="#00D4FF" />
        <TopologySceneContent {...props} />
        <OrbitControls enableDamping dampingFactor={0.08} maxDistance={14} minDistance={3} />
      </Canvas>
    </div>
  );
};
