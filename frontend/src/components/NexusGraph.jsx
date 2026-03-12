import React, { useRef, useEffect, useCallback, useState } from "react";
import ForceGraph3D from "react-force-graph-3d";
import { useLexStore } from "../store/useLexStore";
import * as THREE from "three";

const NexusGraph = () => {
  const fgRef = useRef();
  const {
    graphData,
    isGraphLoading,
    fetchGraph,
    performSearch,
    selectedYear,
    cameraResetTrigger,
  } = useLexStore();
  const [dimensions, setDimensions] = useState({
    width: window.innerWidth,
    height: window.innerHeight,
  });

  // Camera Reset Logic
  useEffect(() => {
    if (fgRef.current && cameraResetTrigger > 0) {
      fgRef.current.cameraPosition(
        { x: 0, y: 0, z: 1000 }, // Home position (Further back)
        { x: 0, y: 0, z: 0 }, // Look at center
        2000, // Duration
      );
    }
  }, [cameraResetTrigger]);

  // Handle Resize
  useEffect(() => {
    const handleResize = () => {
      setDimensions({
        width: window.innerWidth,
        height: window.innerHeight,
      });
    };
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => {
    fetchGraph();
  }, [fetchGraph]);

  const handleNodeClick = useCallback(
    (node) => {
      // 1. Camera Animation
      const distance = 120; // Increased from 60 to prevent over-zooming
      const distRatio = 1 + distance / Math.hypot(node.x, node.y, node.z);

      fgRef.current.cameraPosition(
        { x: node.x * distRatio, y: node.y * distRatio, z: node.z * distRatio },
        node,
        2000,
      );

      // 2. Proactive Search
      // If user clicks an Article, let's fetch its specific summary
      if (node.type === "Article") {
        performSearch(
          `Explain Article ${node.name} and its historical changes`,
        );
      } else if (node.type === "Amendment") {
        performSearch(
          `What changes were brought by the ${node.name} Amendment?`,
        );
      }
    },
    [fgRef, performSearch],
  );

  const isMobile = dimensions.width < 768;

  return (
    <div className="absolute inset-0 z-0 text-white">
      <ForceGraph3D
        ref={fgRef}
        graphData={graphData}
        width={dimensions.width}
        height={dimensions.height}
        backgroundColor="#0a0a0a"
        // Link Styling: DRASYIC HIDING
        linkColor={(link) => {
          const sourceNode =
            typeof link.source === "object" ?
              link.source
            : graphData.nodes.find((n) => n.id === link.source);
          const targetNode =
            typeof link.target === "object" ?
              link.target
            : graphData.nodes.find((n) => n.id === link.target);

          // If either node is from the future, hide the link
          const sourceYear = Number(sourceNode?.year) || 1950;
          const targetYear = Number(targetNode?.year) || 1950;

          if (sourceYear > selectedYear || targetYear > selectedYear)
            return "rgba(0,0,0,0)";
          return "rgba(255, 255, 255, 0.15)";
        }}
        linkWidth={(link) => {
          const sourceNode =
            typeof link.source === "object" ?
              link.source
            : graphData.nodes.find((n) => n.id === link.source);
          const targetNode =
            typeof link.target === "object" ?
              link.target
            : graphData.nodes.find((n) => n.id === link.target);
          const isRelevant =
            sourceNode?.year === selectedYear ||
            targetNode?.year === selectedYear;
          return isRelevant ? 3 : 1;
        }}
        linkDirectionalParticles={(link) => {
          const sourceNode =
            typeof link.source === "object" ?
              link.source
            : graphData.nodes.find((n) => n.id === link.source);
          const targetNode =
            typeof link.target === "object" ?
              link.target
            : graphData.nodes.find((n) => n.id === link.target);
          if (
            sourceNode?.year > selectedYear ||
            targetNode?.year > selectedYear
          )
            return 0;
          return 2;
        }}
        linkDirectionalParticleSpeed={0.008}
        linkDirectionalParticleWidth={1}
        linkDirectionalParticleColor={() => "#d4af37"}
        // Node Styling
        nodeLabel={(node) => `
          <div style="background: rgba(0,0,0,0.9); padding: 10px; border: 1px solid ${
            node.type === "Amendment" ? "#ff3e3e"
            : node.type === "Article" ? "#d4af37"
            : "#3e9cff"
          }; border-radius: 8px; color: white; font-family: serif;">
            <div style="color: ${
              node.type === "Amendment" ? "#ff3e3e"
              : node.type === "Article" ? "#d4af37"
              : "#3e9cff"
            }; font-size: 10px; text-transform: uppercase; letter-spacing: 1px;">${node.type} ${node.year ? `(${node.year})` : ""}</div>
            <div style="font-size: 14px; margin-top: 4px;">${node.name}</div>
          </div>
        `}
        nodeThreeObject={(node) => {
          const nodeYear = Number(node.year) || 1950;
          const isFuture = nodeYear > selectedYear;
          // Only show 'Pulse' (isCurrent) if it's not the base year 1950
          const isCurrent = nodeYear === selectedYear && selectedYear !== 1950;

          // New 3-Tier Color System
          let color = "#d4af37"; // Default Article (Yellow)
          if (node.type === "Amendment") color = "#ff3e3e"; // Red
          if (node.type === "Clause") color = "#3e9cff"; // Blue

          // Geometry & Size
          let size = 4;
          if (node.type === "Amendment") size = 6;
          if (node.type === "Clause") size = 3;

          // STRICT VISIBILITY: Articles and Clauses MUST disappear if the timeline
          // is set to a date before they were created.
          if (isFuture) {
            size = 0.0001;
          }

          if (isCurrent) size *= 1.5;

          const geometry =
            node.type === "Amendment" ? new THREE.OctahedronGeometry(size)
            : node.type === "Article" ? new THREE.SphereGeometry(size)
            : new THREE.BoxGeometry(size, size, size); // Clauses as Cubes

          const material = new THREE.MeshPhongMaterial({
            color: color,
            transparent: true,
            opacity:
              isFuture ? 0
              : isCurrent ? 1
              : 0.7,
            shininess: 100,
            emissive: color,
            emissiveIntensity: isCurrent ? 2 : 0.5,
          });

          return new THREE.Mesh(geometry, material);
        }}
        nodeResolution={isMobile ? 8 : 24}
        enablePointerInteraction={!isMobile}
        enableNavigationControls={!isMobile}
        showNavInfo={false}
        onNodeClick={isMobile ? null : handleNodeClick}
        enableNodeDrag={false}
        onNodeHover={(node) => {
          if (!isMobile) {
            document.body.style.cursor = node ? "pointer" : "default";
          }
        }}
      />
    </div>
  );
};

export default NexusGraph;
