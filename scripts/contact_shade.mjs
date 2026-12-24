import { readFileSync, writeFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createHash } from 'node:crypto'
const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const dir = join(root, 'deliveries/video1_frames/engineering/assembly02/web_tool')
const mod = join(dir,'node_modules/meshoptimizer')
const {MeshoptDecoder:dec} = await import(pathToFileURL(join(mod,'index.js')))
await dec.ready
const input=readFileSync(join(dir,'beni_full.glb'))
const chunk=input.readUInt32LE(12)
const doc=JSON.parse(input.subarray(20,20+chunk))
const raw=input.subarray(28+chunk)
const output={source:createHash('sha256').update(input).digest('hex'),parts:{},total:0}
function buffer(i) {
    const spec=doc.bufferViews[i].extensions.EXT_meshopt_compression
    const {count,byteStride:step,byteOffset:off,byteLength:len,mode}=spec
    const result=new Uint8Array(count*step)
    dec.decodeGltfBuffer(result,count,step,raw.subarray(off,off+len),mode)
    return [result.buffer,step]
}
const chunks=[]
let at=0
const render=JSON.parse(readFileSync(join(dir,'mesh.json')))
for(const node of doc.nodes) {
    if(node.mesh===undefined)continue
    const mesh=doc.meshes[node.mesh]
    if(!node.extras.cover)continue
    const p=mesh.primitives[0]
    const v=doc.accessors[p.attributes.POSITION]
    const f=doc.accessors[p.indices]
    const [positions,stride]=buffer(v.bufferView)
    const [indices,width]=buffer(f.bufferView)
    if(indices.byteLength!==f.count*width||positions.byteLength!==v.count*stride)throw Error(mesh.name)
    output.parts[node.name]={off:at,t:node.translation,q:node.scale[0],stride,width,count:v.count,n:f.count,parent:render.items[node.name].parent}
    chunks.push(Buffer.from(positions),Buffer.from(indices))
    at+=positions.byteLength+indices.byteLength
    output.total+=v.count
}
output.groups=render.groups
const bin=Buffer.concat(chunks)
output.hash=createHash('sha256').update(bin).digest('hex')
writeFileSync(join(dir,'geometry.bin'),bin)
writeFileSync(join(dir,'geometry.json'),JSON.stringify(output))
console.log('exterior',Object.keys(output.parts).length,output.total)
