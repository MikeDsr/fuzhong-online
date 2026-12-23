/** Builds a collider's search tree in its own thread (world.ts treeFor): on the page it stopped everything for up to a second. */
import { BufferAttribute, BufferGeometry } from 'three';
import { MeshBVH } from 'three-mesh-bvh';

const me = self as unknown as { onmessage: (e: MessageEvent<{ id: number; pos: Float32Array }>) => void; postMessage(m: unknown, t: Transferable[]): void };
me.onmessage = ({ data: { id, pos } }) => {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(pos, 3));
  g.computeBoundingBox();
  g.computeBoundingSphere();
  const b = g.boundingBox!, c = g.boundingSphere!;
  const s = MeshBVH.serialize(new MeshBVH(g), { cloneBuffers: false });
  me.postMessage({ id, s, box: [...b.min.toArray(), ...b.max.toArray()], ball: [...c.center.toArray(), c.radius] }, [...new Set([...(s.roots as ArrayBuffer[]), (s.index as Uint32Array).buffer as ArrayBuffer])]);
};
