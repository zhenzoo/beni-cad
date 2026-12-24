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
function read(mesh) {
    const p=mesh.primitives[0]
    const v=doc.accessors[p.attributes.POSITION]
    const f=doc.accessors[p.indices]
    const [positions,stride]=buffer(v.bufferView)
    const [indices,width]=buffer(f.bufferView)
    const Type=width===4?Uint32Array:Uint16Array
    const x=new Int16Array(positions),t=new Type(indices),d=stride/2
    const vid=new Uint32Array(v.count),names=new Map()
    for(let i=0;i<v.count;i++) {
        const code=4294967296*(32768+x[i*d])+65536*(32768+x[i*d+1])+32768+x[i*d+2]
        if(!names.has(code))names.set(code,i)
        vid[i]=names.get(code)
    }
    const count=t.length/3, nx=new Float32Array(count),ny=new Float32Array(count),nz=new Float32Array(count)
    const connections=new Map(),keep=[]
    const threshold=Math.cos(33*Math.PI/180)
    const check=(a,b,tri)=>{
        const u=vid[a],w=vid[b]
        if(u===w)return
        const key=Math.min(u,w)*v.count+Math.max(u,w)
        const neighbor=connections.get(key)
        if(neighbor===undefined)connections.set(key,tri)
        else {
            if(nx[tri]*nx[neighbor]+ny[tri]*ny[neighbor]+nz[tri]*nz[neighbor]<threshold)keep.push(u,w)
            connections.delete(key)
        }
    }
    for(let i=0;i<count;i++) {
        const u=t[i*3],a=t[i*3+1],b=t[i*3+2]
        const ax=x[d*a]-x[d*u], ay=x[d*a+1]-x[d*u+1], az=x[d*a+2]-x[d*u+2]
        const bx=x[d*b]-x[d*u], by=x[d*b+1]-x[d*u+1], bz=x[d*b+2]-x[d*u+2]
        const q=ay*bz-az*by,r=az*bx-ax*bz,s=ax*by-ay*bx,l=Math.sqrt(q*q+r*r+s*s)
        if(!l)continue
        nx[i]=q/l
        ny[i]=r/l
        nz[i]=s/l
        check(u,a,i)
        check(a,b,i)
        check(b,u,i)
    }
    for(const key of connections.keys())keep.push(Math.floor(key/v.count),key%v.count)
    if(keep.some(i=>i<0||i>=v.count))throw Error(mesh.name)
    output.parts[mesh.name]=[width,Buffer.from(Type.from(keep).buffer).toString('base64')]
    output.total+=keep.length/2
}
for(const mesh of doc.meshes)read(mesh)
writeFileSync(join(dir,'edges.json'),JSON.stringify(output))
console.log('edges',Object.keys(output.parts).length,output.total)
