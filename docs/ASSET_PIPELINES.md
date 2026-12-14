# Asset pipelines

| Recipe | Production approach | Output / validation |
|---|---|---|
| Procedural static mesh | Blender headless or vetted geometry library; CPU or GPU depending on algorithm | FBX preferred, or GLB after verified importer; meters-to-centimeters, orientation, UVs, normals, bounds, material slots, collision |
| AI mesh | Select an open-weight text/image-to-3D backend after model card/license and GPU fit review | Mesh plus source image provenance, topology review, decimation, UVs, baked textures; no quality guarantees |
| Texture generation | Procedural or licensed diffusion backend on CUDA; generate maps explicitly | Base color sRGB, roughness/metallic/AO linear, tangent normal linear; PNG, channel packing documented; review seams and normals |
| Mesh optimization | Blender decimate / verified simplification library; preserve source, UV seams and silhouette; bake high-to-low details where appropriate | LOD0/1/2 or Nanite candidate, measured face counts and bounds; no invalid faces, check collision |
| Terrain | Seeded noise/erosion; CUDA when implemented and measured; valid Landscape grid | 16-bit grayscale PNG, optional weight maps, scale in cm, height range, orientation, reproducible seed |
| Texture baking | Headless Blender Cycles with verified compatible device, otherwise explicit CPU | Maps, UV overlap review, ray distance, tangent basis, actual backend |

Suggested starting budgets, not guarantees: individual small props 5k–30k triangles, hero props 30k–100k subject to measured scene cost; 1K/2K textures for ordinary props, 4K only justified; prefer packed maps where supported, streaming mips, sensible LODs and instancing. Use a 505 or 1009 heightmap only after confirming landscape component layout. Starter uses 505 or 1009, and its image generation is a procedural smoke test rather than real erosion or physically measured materials. Do not assume Nanite eliminates memory use. Maintain separate source archive and game-ready derivative. Log source and final file size and geometry/texture metrics; measure actual Unreal residency, not merely disk sizes.

GPU routing: CUDA is useful for diffusion and tensor operations; decimation and file conversion may be CPU-only. Offload only work that is actually run on the worker. Verify commercial rights for models and inputs before use; no model downloads in starter. For textures, a generated grayscale signal is not physically accurate roughness or height; validate production maps by material preview.
