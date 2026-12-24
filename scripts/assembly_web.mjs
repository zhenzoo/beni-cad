import { readFileSync, writeFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { createHash } from 'node:crypto'
const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const dir = join(root, 'deliveries/video1_frames/engineering/assembly02/web_tool')
const mod = join(dir,'node_modules/meshoptimizer')
const { MeshoptEncoder: enc, MeshoptDecoder: dec, MeshoptSimplifier: sim } = await import(pathToFileURL(join(mod,'index.js')))
await Promise.all([enc.ready,dec.ready,sim.ready])
const digest = b=>createHash('sha256').update(b).digest('hex')
const src = JSON.parse(readFileSync(join(dir,'mesh.json')))
const raw = readFileSync(join(dir,'../studio04/corners.bin'))
if (src.binary!==digest(raw)) throw Error('geometry changed')
const info = {manifest:src.manifest,cad:src.cad,inputs:src.binary,faces:0,vertices:0,original:0,models:{},minq:Infinity,maxq:0,exact:0,lossy:0,streams:0}
const doc = {
    asset:{version:'2.0',generator:'Beni / FreeCAD + Blender',extras:{cad:src.cad,manifest:src.manifest}},
    scene:0,scenes:[{name:'Beni',nodes:[0]}],nodes:[],meshes:[],accessors:[],bufferViews:[],buffers:[],
    extensionsUsed:['KHR_mesh_quantization','EXT_meshopt_compression'],
    extensionsRequired:['KHR_mesh_quantization','EXT_meshopt_compression'],
    materials:[],textures:[],images:[]
}
const put = (where,value)=>where.push(value)-1
const chunks=[]
let length=0
let expanded=0
function append(bytes){
    const offset=length
    chunks.push(Buffer.from(bytes))
    length+=bytes.byteLength
    const pad=(4-(length%4))%4
    if(pad>0)chunks.push(Buffer.alloc(pad))
    length+=pad
    return offset
}
function stream(bytes,count,stride,mode){
    const blob=enc.encodeGltfBuffer(bytes,count,stride,mode,0)
    const check=new Uint8Array(count*stride)
    dec.decodeGltfBuffer(check,count,stride,blob,mode)
    if(Buffer.compare(check,bytes)!==0){
        if(mode!=='TRIANGLES')throw Error('vertex readback')
        const Type=stride===4?Uint32Array:Uint16Array
        const decoded=new Type(check.buffer)
        const base=new Type(bytes.buffer,bytes.byteOffset,count)
        for(let i=0;i<count;i+=3){
            if(![0,1,2].some(d=>base[i]===decoded[i+d] &&base[i+1]===decoded[i+(d+1)%3] &&base[i+2]===decoded[i+(d+2)%3]))throw Error('index readback')
        }
    }
    const meta={buffer:0,byteLength:blob.byteLength,byteOffset:append(blob),byteStride:stride,count,mode}
    const view={buffer:1,byteOffset:expanded,byteLength:count*stride,extensions:{EXT_meshopt_compression:meta}}
    if(mode==='ATTRIBUTES'){view.byteStride=stride;view.target=34962}
    else view.target=34963
    expanded+=Math.ceil(view.byteLength/4)*4
    info.streams++
    return put(doc.bufferViews,view)
}
const bitmaps=new Map()
const matCache=new Map()
function material(row){
    const c=row.cmf
    const tag=JSON.stringify([row.material,c.hex,c.roughness,c.metalness,c.coat,row.texture])
    if(matCache.has(tag))return matCache.get(tag)
    const color=c.hex.slice(1).match(/../g).map(v=>parseInt(v,16)/255).map(v=>v<.04045?v/12.92:Math.pow((v+.055)/1.055,2.4))
    const p={baseColorFactor:row.texture?[1,1,1,1]:[...color,1],roughnessFactor:c.roughness,metallicFactor:c.metalness}
    const mat={name:row.material,pbrMetallicRoughness:p}
    if(row.texture){
        if(!bitmaps.has(row.texture)){
            const img=readFileSync(join(dir,row.texture))
            const index=put(doc.bufferViews,{buffer:0,byteOffset:append(img),byteLength:img.length})
            const source=put(doc.images,{bufferView:index,mimeType:'image/jpeg'})
            bitmaps.set(row.texture,put(doc.textures,{source}))
        }
        p.baseColorTexture={index:bitmaps.get(row.texture)}
    }
    const ix=put(doc.materials,mat)
    matCache.set(tag,ix)
    return ix
}
function config(k,r,span){
    if(r.triangles<220 || r.texture)return [1.,0.]
    if(k.includes('_Tread_') || k.includes('_Sidewall_'))return [.24,.064]
    if(k.includes('Wheel_') && k.includes('_Hub_') && k.includes('_Motor_Core_'))return [.16,.058]
    if(k.includes('Wind') || k.includes('_Stator_') || k.includes('_Pins'))return [.26,.033]
    if(/^(CU_|ENIG|SAC|SOLDER|PCB_GLASS|PI_ROLL|TIN_PLATE)/.test(r.material))return [.3,Math.min(.021,span*.00095)]
    if(k.endsWith('_Diffuser') || k.includes('Prime_') || k.includes('_Window'))return [.82,.015]
    return r.display?[.49,.041]:[.32,Math.min(.049,span*.00245)]
}
function bake(k,r){
    const off=raw.byteOffset+r.offset
    const total=r.vertices
    const xyz=new Float32Array(raw.buffer,off,total*3)
    const step=r.texture?3:1
    const corners=new Int32Array(raw.buffer,off+12*total,total*step)
    const qoff=off+total*(12+4*step)
    let ix=new Uint32Array(raw.buffer,qoff,r.triangles*3)
    if(qoff+ix.byteLength!==off+r.size) throw Error(k+' misplaced stream')
    const low=[Infinity,Infinity,Infinity],high=[-Infinity,-Infinity,-Infinity]
    for(let j=0;j<total;j++){
        for(let a=0;a<3;a++){
            low[a]=Math.min(low[a],xyz[j*3+a]);high[a]=Math.max(high[a],xyz[j*3+a])
        }
    }
    const span=Math.max(...high.map((x,n)=>x-low[n]))
    const [ratio,limit]=config(k,r,span)
    let error=0
    if(ratio<1.){
        const [pruned,err]=sim.simplify(ix,xyz,3,Math.ceil(r.triangles*ratio)*3,limit,['ErrorAbsolute','PreserveFolds'])
        if(pruned.length>6 && err<=limit){ix=pruned;error=err}
    }
    if(ix.length===r.triangles*3)info.exact++
    else info.lossy++
    const [map,count]=enc.reorderMesh(ix,true,true)
    const unit=span/65520
    if(!(count>0 && unit>0))throw Error(k+' empty result')
    const ctr=low.map((v,n)=>(v+high[n])*.5)
    const stride=r.texture?16:12
    const pixels=new Uint8Array(count*stride)
    const nums=new Int16Array(pixels.buffer)
    const oct=new Int32Array(pixels.buffer)
    const mina=[Infinity,Infinity,Infinity],maxa=[-Infinity,-Infinity,-Infinity]
    for(let j=0;j<total;j++){
        const dst=map[j]
        if(dst===undefined||dst>=count)continue
        const p=dst*(stride/2)
        for(let a=0;a<3;a++){
            const q=Math.round((xyz[j*3+a]-ctr[a])/unit)
            nums[p+a]=q
            if(q!==nums[p+a])throw Error(JSON.stringify({k,j,dst,p,a,q,value:nums[p+a],count,total,unit,ctr,map:map.length}))
            mina[a]=Math.min(mina[a],q);maxa[a]=Math.max(maxa[a],q)
        }
        oct[p/2+2]=corners[step*j]
        if(r.texture){
            nums[p+6]=Math.max(0,Math.min(65535,corners[step*j+1]*2))
            nums[p+7]=Math.max(0,Math.min(65535,corners[step*j+2]*2))
        }
    }
    const vert=stream(pixels,count,stride,'ATTRIBUTES')
    const isLarge=count>=65535
    const indices=isLarge?ix:new Uint16Array(ix)
    const bytes=new Uint8Array(indices.buffer,indices.byteOffset,indices.byteLength)
    const index=stream(bytes,ix.length,isLarge?4:2,'TRIANGLES')
    const a={POSITION:put(doc.accessors,{bufferView:vert,componentType:5122,count,type:'VEC3',min:mina,max:maxa}),
             NORMAL:put(doc.accessors,{bufferView:vert,byteOffset:8,componentType:5120,count,type:'VEC3',normalized:true})}
    if(r.texture)a.TEXCOORD_0=put(doc.accessors,{bufferView:vert,byteOffset:12,componentType:5123,count,type:'VEC2',normalized:true})
    const triangles=put(doc.accessors,{bufferView:index,componentType:isLarge?5125:5123,count:ix.length,type:'SCALAR'})
    const primitive={indices:triangles,attributes:a,material:material(r)}
    const mesh=put(doc.meshes,{name:k,primitives:[primitive]})
    const q=unit*.001
    info.faces+=ix.length/3
    info.original+=r.triangles
    info.vertices+=count
    info.minq=Math.min(info.minq,unit)
    info.maxq=Math.max(info.maxq,unit)
    info.models[k]={triangles:ix.length/3,original:r.triangles,n:count,texture:r.texture,allowance:limit,metric:error}
    return {name:k,mesh,translation:ctr.map(v=>v*.001),scale:[q,q,q],extras:{body:r.display,cover:r.outside}}
}
const groups={}
for(const [name,g] of Object.entries(src.groups)){
    const {parent,...matrix}=g
    groups[name]=put(doc.nodes,{name,children:[],...matrix})
}
doc.scenes[0].nodes=[groups.Beni_Root]
for(const [name,g] of Object.entries(src.groups))if(g.parent)doc.nodes[groups[g.parent]].children.push(groups[name])
for(const [name,r] of Object.entries(src.items)){
    const result=bake(name,r)
    doc.nodes[groups[r.parent]].children.push(put(doc.nodes,result))
    if(doc.meshes.length%300===0)console.log(name,doc.meshes.length,info.faces,length)
}
for(const node of doc.nodes)if(node.children&&!node.children.length)delete node.children
doc.buffers=[{byteLength:length},{byteLength:expanded,extensions:{EXT_meshopt_compression:{fallback:true}}}]
function word(...n){const a=Buffer.alloc(4*n.length);n.forEach((v,i)=>a.writeUInt32LE(v,i*4));return a}
let blob=Buffer.from(JSON.stringify(doc))
blob=Buffer.concat([blob,Buffer.alloc((4-blob.length%4)%4,32)])
const glb=Buffer.concat([word(0x46546c67,2,28+blob.length+length,blob.length,0x4e4f534a),blob,word(length,0x004e4942),...chunks])
if(glb.length!==glb.readUInt32LE(8))throw Error('size')
info.glb=digest(glb)
info.textures=doc.textures.length
info.compressed=length
info.expanded=expanded
info.optimizer=JSON.parse(readFileSync(join(mod,'package.json'))).version
writeFileSync(join(dir,'beni_full.glb'),glb)
writeFileSync(join(dir,'web_scene_audit.json'),JSON.stringify(info))
console.log('assembled',info.original,info.faces,info.vertices,info.maxq,info.compressed,info.expanded,glb.length,info.streams)
