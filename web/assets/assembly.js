const Assembly = (() => {
    const T = THREE
    const rig = window.BENI_RIG
    const book = window.BENI_MANIFEST
    const drive = rig.drive
    const el = id => document.getElementById(id)
    const by = fn => book.parts.filter(fn).map(p => p.id)
    const groups = new Map()
    const flexible = []
    const v = (x=0,y=0,z=0) => new T.Vector3(x,y,z)
    const ease = (t,a,b) => {
        const u = T.MathUtils.clamp((t-a)/(b-a),0,1)
        return u*u*u*(10+u*(6*u-15))
    }
    const std = book.variants.standard, off = book.variants.offroad
    const tray = new Map()
    const halo = []
    let floor, backdrop, studioEnv, lock, animation
    let dirty = true
    let total = 0
    function clouds() {
        const env = new T.Scene()
        env.background = new T.Color(.071,.082,.096)
        const sheet = new T.PlaneGeometry(1,1)
        for (const [x,y,z,w,h,i,color] of [
            [2.2,2.75,1.8,2.6,2.05,3.8,0xfff7ee],
            [-2.15,1.46,-2.3,.57,2.9,5.2,0xd7e9ff],
            [1.85,.24,-2.4,1.12,2.22,2.4,0xe5efff],
            [-.15,3.45,.16,1.8,1.44,1.9,0xf5f9ff],
            [-2,-.78,1.33,2.3,.81,.05,0x677582]
        ]) {
            const panel = new T.Mesh(sheet,new T.MeshBasicMaterial({color:new T.Color(color).convertSRGBToLinear().multiplyScalar(i),toneMapped:false}))
            panel.position.set(x,y,z)
            panel.scale.set(w,h,1)
            panel.lookAt(0,0,0)
            env.add(panel)
        }
        const filter = new T.PMREMGenerator(renderer)
        const result = filter.fromScene(env,.018,.05,12)
        filter.dispose()
        env.children.forEach(o=>o.material.dispose())
        sheet.dispose()
        return result
    }
    function charcoal() {
        const node = document.createElement('canvas')
        node.width=256
        node.height=768
        const ctx=node.getContext('2d')
        const gradient=ctx.createLinearGradient(0,0,0,node.height)
        gradient.addColorStop(0,'#030609')
        gradient.addColorStop(.56,'#0a0e12')
        gradient.addColorStop(1,'#161c22')
        ctx.fillStyle=gradient
        ctx.fillRect(0,0,node.width,node.height)
        return new T.CanvasTexture(node)
    }
    const floorInk={
        markMap:{value:null},treadCenter:{value:.0966},treadRadius:{value:.04},
        markStrip:{value:Array.from({length:3},()=>v(0,-1,0))}
    }
    const rubber={}
    function paint(frame,q,origin) {
        const slots=floorInk.markStrip.value
        const now=q[0]+origin
        let count=0
        if(frame&&frame.parts&&frame.parts.length) {
            for(let i=frame.marks.length-1;i>=0&&count<slots.length;i--) {
                const patch=frame.marks[i]
                if(now<patch[0]||now-patch[1]>1.48)continue
                slots[count++].set(patch[0],Math.min(patch[1],now),patch[2])
            }
        }
        while(count<slots.length)slots[count++].set(0,-1,0)
    }
    function loadInk() {
        const loader=new T.TextureLoader()
        for(const k of ['Standard','OffRoad']){
            const sheet=loader.load('data:image/png;base64,'+rig.imprint[k],refresh)
            sheet.flipY=false
            sheet.wrapS=T.RepeatWrapping
            sheet.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
            rubber[k]=sheet
        }
        floorInk.markMap.value=rubber.Standard
    }
    function setup() {
        loadInk()
        studioGroup = new T.Group()
        scene.add(studioGroup)
        envGroups.studio = studioGroup
        scene.add(keyLight.target)
        studioEnv = clouds()
        backdrop = charcoal()
        const mat = new T.MeshStandardMaterial({color:0x222933,roughness:.585,metalness:.095,envMapIntensity:.115,depthWrite:false,transparent:true})
        mat.color.convertSRGBToLinear()
        mat.onBeforeCompile = s => {
            s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>',
                '#include <color_fragment>\nfloat r=length(vViewPosition); diffuseColor.a=1.0-smoothstep(1.05,2.74,r);')
            Object.assign(s.uniforms,floorInk)
            s.vertexShader='varying vec2 onFloor;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nonFloor=position.xy+vec2(modelMatrix[3].x,-modelMatrix[3].z);')
            s.fragmentShader='uniform sampler2D markMap;uniform vec3 markStrip[3];uniform float treadCenter;uniform float treadRadius;varying vec2 onFloor;\n'+s.fragmentShader.replace('#include <tonemapping_fragment>',`
                vec3 paint=gl_FragColor.rgb;
                vec3 graphite=vec3(.012,.017,.023)+paint/(1.+paint*12.)*.86;
                float streak=0.;
                float offset=onFloor.y-(onFloor.y>0.?treadCenter:-treadCenter);
                float across=(.5-offset/.032)*.5+(onFloor.y>0.?0.:.5);
                for(int i=0;i<3;i++) {
                    vec3 strip=markStrip[i];
                    float at=(onFloor.x-strip.z)/(6.2831853*treadRadius);
                    float printL=texture2D(markMap,vec2(at,across)).r;
                    float depth=smoothstep(strip.x-.015,strip.x+.01,onFloor.x)*(1.-smoothstep(strip.y,strip.y+.003,onFloor.x));
                    depth*=1.-smoothstep(.48,1.38,strip.y-onFloor.x);
                    streak=max(streak,depth*printL);
                }
                float grit=fract(52.98*fract(dot(floor(onFloor*990.),vec2(.0671,.00584))));
                float mask=1.-smoothstep(.014,.016,abs(offset));
                gl_FragColor.rgb=graphite*(.982+.036*grit)*(1.-mask*streak*.49);
                #include <tonemapping_fragment>
            `)
        }
        floor = new T.Mesh(new T.PlaneGeometry(18,18),mat)
        floor.rotation.x=-Math.PI/2
        floor.receiveShadow=true
        floor.renderOrder=-10
        studioGroup.add(floor)
        const shade=document.createElement('canvas')
        shade.width=shade.height=128
        const ctx=shade.getContext('2d')
        const g=ctx.createRadialGradient(64,64,2,64,64,64)
        g.addColorStop(0,'rgba(0,0,0,.93)')
        g.addColorStop(.26,'rgba(0,0,0,.63)')
        g.addColorStop(.63,'rgba(0,0,0,.21)')
        g.addColorStop(1,'rgba(0,0,0,0)')
        ctx.fillStyle=g
        ctx.fillRect(0,0,128,128)
        const map=new T.CanvasTexture(shade)
        for(const w of [-1,1,0]) {
            const blur=new T.Mesh(new T.PlaneGeometry(w?.092:.39,w?.064:.32),new T.MeshBasicMaterial({map,transparent:true,depthWrite:false,toneMapped:false}))
            blur.rotation.x=-Math.PI/2
            blur.renderOrder=-5
            halo.push(blur)
            studioGroup.add(blur)
        }
        renderer.shadowMap.autoUpdate=false
        controls.addEventListener('change',()=>{dirty=true})
        document.addEventListener('input',()=>refresh(),true)
        document.addEventListener('click',()=>refresh(),true)
        window.addEventListener('resize',()=>refresh())
        lighting()
    }
    function lighting() {
        const inside=envMode==='studio'
        scene.environment = inside ? studioEnv.texture : null
        renderer.toneMappingExposure=inside?.78:1.05
        keyLight.shadow.bias=inside?-.000095:-.0005
        keyLight.shadow.normalBias=inside?.00032:.006
        const cam=keyLight.shadow.camera
        const d=inside?(explodeFactor>.01?.53:.266):14
        Object.assign(cam,{left:-d,right:d,top:d,bottom:-d,near:inside?.045:.2,far:inside?3.35:45})
        cam.updateProjectionMatrix()
        if(inside) {
            scene.fog=null
            scene.background=backdrop
            keyLight.intensity=1.57
            keyLight.color.setHex(0xfff6eb)
            keyLight.position.set(PHYS.x+.70,1.02,.54)
            keyLight.target.position.set(PHYS.x,.094,0)
            fillLight.position.set(-.96,.64,-.5)
            fillLight.color.setHex(0xc9e2ff)
            fillLight.intensity=1.03
            hemiLight.intensity=.19
            hemiLight.color.setHex(0xe7f1ff)
            hemiLight.groundColor.setHex(0x817b73)
        } else {
            fillLight.position.set(-5,3.5,-4.5)
            fillLight.intensity=.45
            keyLight.target.position.set(0,0,0)
        }
        controls.maxPolarAngle=inside?Math.PI:.48*Math.PI
        refresh()
    }
    function refresh() {
        dirty=true
        if(renderer)renderer.shadowMap.needsUpdate=true
    }
    function touch() {
        if(envMode!=='studio')return
        if(beniContainer&&beniRoot&&PHYS.action==='idle')service()
        const part=isolateMode!=='all'
        const below=camera.position.y<.002
        floor.visible=!part&&!below
        floor.position.x=PHYS.x
        keyLight.position.x=PHYS.x+.7
        keyLight.target.position.x=PHYS.x
        const spread=explodeFactor>.005
        const clearance=Math.max(0,PHYS.clearance||0)
        for (const [i,item] of halo.entries()) {
            item.visible=floor.visible&&!spread&&sliceAxis==='off'&&femMode==='off'
            if(!item.visible)continue
            const p=i<2?[joints.lw,joints.rw][i]:beniContainer
            p.getWorldPosition(item.position)
            const gap=i===2?clearance:Math.max(0,item.position.y-wheelRadiusM())
            item.position.y=.00014
            item.material.opacity=(i===2?.38:.88)*Math.exp(-gap*(i===2?12:54))
        }
    }
    function material(mesh,m) {
        const f=m.cmf
        const k=m.material_key
        const layer=mesh.material.map
        const eye=k==='LED_EYE_EMISSIVE'
        const cell=k==='SOC_LIGHT'
        const glass=k==='OPTICAL_GLASS'||k==='COVER_GLASS'
        const texture=layer?0xffffff:f.hex
        const mat = new T.MeshPhysicalMaterial({
            color:new T.Color(texture).convertSRGBToLinear(), map:layer,
            roughness:f.roughness,metalness:f.metalness,
            clearcoat:f.coat||0,clearcoatRoughness:Math.max(.056,f.roughness*.68),
            envMapIntensity:glass?.76:.46,
            side:T.FrontSide
        })
        if (layer) {
            layer.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy())
            layer.encoding=T.sRGBEncoding
        }
        if (eye||cell) {
            mat.emissive.setHex(eye?0xd4ecff:0x33fa93).convertSRGBToLinear()
            mat.emissiveIntensity=eye?.34:1.32
            if(eye)eyeMats.push(mat)
        }
        if(glass) {
            mat.color.setHex(0x101a28).convertSRGBToLinear()
            mat.roughness=.091
            mat.metalness=.37
            mat.clearcoat=.63
            mat.clearcoatRoughness=.075
        }
        const grain=k.startsWith('PC_ABS')||k==='RUBBER_TIRE'||k==='ALU_6061'
        if (grain||eye||glass) {
            const power=grain?(k==='RUBBER_TIRE'?'.072':k==='ALU_6061'?'.077':'.055'):'.0'
            mat.customProgramCacheKey=()=>String(eye)+'_'+String(glass)+'_'+power
            mat.onBeforeCompile=s=>{
                if(grain) s.fragmentShader=s.fragmentShader.replace('#include <roughnessmap_fragment>',
                    '#include <roughnessmap_fragment>\nfloat mottling=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5;roughnessFactor=clamp(roughnessFactor + mottling*.105,.05,1.);diffuseColor.rgb*=1.+mottling*'+power+';')
                if(eye||glass) s.fragmentShader=s.fragmentShader.replace('#include <emissivemap_fragment>',
                    '#include <emissivemap_fragment>\nfloat nv=clamp(dot(normal,normalize(vViewPosition)),0.,1.);'+(eye?'totalEmissiveRadiance*=mix(.09,1.,pow(nv,3.));diffuseColor.rgb*=mix(.48,.94,nv);':'diffuseColor.rgb+=pow(1.-nv,2.)*vec3(.02,.09,.24);'))
            }
        }
        if(rig.shade[m.id]) {
            const values=new Uint8Array(b64ToArrayBuffer(rig.shade[m.id]))
            if(values.length!==mesh.geometry.attributes.position.count)throw Error('Vertex count '+m.id)
            mesh.geometry.setAttribute('occlusion',new T.BufferAttribute(values,1,true))
            const shader=mat.onBeforeCompile.bind(mat)
            const key=mat.customProgramCacheKey()
            mat.customProgramCacheKey=()=>key+'_occlusion'
            mat.onBeforeCompile=(s,r)=>{
                shader(s,r)
                s.uniforms.asBuilt=ambient
                s.vertexShader='attribute float occlusion;varying float contact;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n contact=occlusion;')
                s.fragmentShader='varying float contact;uniform float asBuilt;\n'+s.fragmentShader.replace('#include <tonemapping_fragment>','gl_FragColor.rgb*=mix(1.,contact,asBuilt);\n#include <tonemapping_fragment>')
            }
        }
        return mat
    }
    function register(obj) {
        if (obj.name==='Beni_Root') obj.position.set(0,0,0)
        if (drive.groups[obj.name]) groups.set(obj.name,[obj,drive.groups[obj.name]])
        if (obj.userData.follow) flexible.push(obj)
        if (!obj.isMesh)return
        const meta=partMap.get(obj.name)
        if(!meta||partNodes.has(obj.name))throw Error('Unregistered assembly item '+obj.name)
        const mat=material(obj,meta)
        obj.material=mat
        obj.castShadow=obj.receiveShadow=true
        obj.userData.partId=obj.name
        pickables.push(obj)
        obj.updateMatrix()
        const rec={obj,mat,meta,meshes:[obj],basePos:obj.position.clone(),baseMatrix:obj.matrix.clone(),edgeLines:[],initialColor:mat.emissive.clone(),emission:mat.emissiveIntensity}
        partNodes.set(obj.name,rec)
        const id=rig.exploded.objects[obj.name]
        if(id) {
            const q=rig.exploded.bends[obj.name]
            if(q) {
                const attr=obj.geometry.getAttribute("position")
                if(attr.count!==q.n||attr.normalized)throw Error("Vertex count "+obj.name)
                const base=new Float32Array(3*q.n)
                for(let i=0;i<q.n;i++){
                    base[3*i]=attr.getX(i)
                    base[3*i+1]=attr.getY(i)
                    base[3*i+2]=attr.getZ(i)
                }
                const position=new T.BufferAttribute(base.slice(),3)
                position.setUsage(T.DynamicDrawUsage)
                const delta=new Float32Array(b64ToArrayBuffer(q.delta))
                if(delta.length!==base.length)throw Error("Shape "+obj.name)
                obj.geometry.setAttribute("position",position)
                rec.flex={base,delta,position,weight:0}
            }
            if(!tray.has(id))tray.set(id,[])
            tray.get(id).push(rec)
        }
    }
    function articulate() {
        const h=PHYS.l1-drive.hip
        const b=T.MathUtils.clamp((PHYS.l2-drive.lo)/(drive.hi-drive.lo),0,1)
        const spin=PHYS.wheelAngle
        for(const [node,p] of groups.values()) {
            const r=b*(p.knee.length-1)
            const l=Math.floor(r)
            const m=p.knee[l]
            const n=p.knee[Math.min(p.knee.length-1,l+1)]
            const at=i=>m[i]+(n[i]-m[i])*(r-l)+h*p.hip[i]+spin*p.spin[i]
            const a=at(3)
            node.rotation.z=a
            if(p.pivot) {
                const [x,y]=p.pivot
                const c=1-Math.cos(a),s=Math.sin(a)
                node.position.set(x*c+y*s,y*c-x*s,at(2))
            }else node.position.set(at(0),at(1),at(2))
        }
        if(joints.head)joints.head.rotation.y=PHYS.headYaw
        flexible.forEach(node=>{node.rotation.y=PHYS.headYaw*node.userData.follow})
    }
    function deform(rec,weight) {
        const f=rec.flex
        if(!f||f.weight===weight)return
        if(weight===0)f.position.array.set(f.base)
        else for(let i=0;i<f.base.length;i++)f.position.array[i]=f.base[i]+weight*f.delta[i]
        f.weight=weight
        f.position.needsUpdate=true
        rec.obj.geometry.computeBoundingSphere()
        rec.obj.geometry.computeBoundingBox()
    }
    function restore(rec) {
        deform(rec,0)
        rec.baseMatrix.decompose(rec.obj.position,rec.obj.quaternion,rec.obj.scale)
    }
    function spread(t) {
        const sample=Math.max(0,Math.min(100,Math.round(t*100)))
        const delta=new T.Matrix4()
        const local=new T.Matrix4()
        for(const [id,items] of tray.entries()) {
            const tr=rig.exploded.paths[id]
            if(!tr.motion)tr.motion=new Float32Array(b64ToArrayBuffer(tr.matrices))
            delta.fromArray(tr.motion,sample*16)
            for(const rec of items) {
                if(sample===0){restore(rec);continue}
                if(tr.weight)deform(rec,tr.weight[sample])
                local.copy(delta).multiply(rec.baseMatrix)
                local.decompose(rec.obj.position,rec.obj.quaternion,rec.obj.scale)
            }
        }
        beniContainer.updateMatrixWorld(true)
        lighting()
        visibility()
    }
    const ambient={value:1}
    const hidden = new Set()
    function family(m) {
        const k=m.id
        if (/Head_RF|Antenna|_UWB_/.test(k))return 'rf'
        if (/Head_Speaker|Head_Mic|_Mic\d|_Eye[LR]_|Head_Eye|Head_Diffuser|Eye_/.test(k))return 'interaction'
        if (/Head_Prime|Stereo|_Sensor_|_EyeCam/.test(k))return 'vision'
        if (/Fastener|_Screw|_Bolt|_Insert/.test(k))return 'fasteners'
        if (m.is_outer_shell||m.subsystem==='housing')return 'outer_shell'
        if (m.subsystem==='head_electronics')return 'electronics'
        if (['motor','wheel_std','wheel_offroad'].includes(m.subsystem))return 'drivetrain'
        if (m.subsystem==='perception'||m.subsystem==='optical_element')return 'vision'
        if (m.subsystem==='head_mount')return 'head'
        return m.subsystem
    }
    function toggleFamily(k,on) {
        if(on)hidden.delete(k)
        else hidden.add(k)
        visibility()
    }
    function edge(rec) {
        if(rec.edgeLines.length)return
        const [stride,data]=rig.edges[rec.meta.id]
        if(!data)return
        const geo = new T.BufferGeometry()
        geo.setAttribute('position',rec.obj.geometry.attributes.position)
        const raw=b64ToArrayBuffer(data)
        geo.setIndex(new T.BufferAttribute(stride===2?new Uint16Array(raw):new Uint32Array(raw),1))
        if(!cadEdgeMat)cadEdgeMat=new T.LineBasicMaterial({color:0x101820,transparent:true,opacity:.64,depthWrite:false,clippingPlanes:activeClipPlanes})
        const ls=new T.LineSegments(geo,cadEdgeMat)
        ls.renderOrder=5
        rec.obj.add(ls)
        rec.edgeLines.push(ls)
    }
    function visibility() {
        const variant=wheelType==='std'?'standard':'offroad'
        const open=shellOpacity<.999||xrayMode||sliceAxis!=='off'||explodeFactor>.0001||hidden.size>0||femMode!=='off'
        const solo=isolateMode!=='all'
        ambient.value=solo?.12:(open?.51:1)
        total=0
        for(const [pid,r] of partNodes.entries()) {
            const m=r.meta
            const shell=m.is_outer_shell
            const allowed=!hidden.has(family(m))&&(m.variant==='common'||m.variant===variant)
            const alpha=solo||!shell?1:xrayMode?.123:shellOpacity
            r.userVisible=allowed
            r.obj.visible=solo?isolatePartIds.has(pid):allowed&&alpha>.001&&(open||r.obj.userData.body)
            if (femMode!=='off')r.obj.visible=false
            if(!r.obj.visible)continue
            total++
            const mat=r.mat
            mat.transparent=alpha<1
            mat.opacity=alpha
            mat.depthWrite=alpha>.77
            r.obj.castShadow=alpha>.72
            const edgeOn=cadEdgesOn||(!solo&&shell&&xrayMode)
            if(edgeOn)edge(r)
            for(const line of r.edgeLines)line.visible=edgeOn
        }
        const f=el('val-parts')
        if(f)f.textContent=solo?isolatePartIds.size+' 个对象':(wheelType==='std'?std:off).members.toLocaleString('en-US')+' 个在装'
        refresh()
    }
    function fit(ids,cfg) {
        beniContainer.updateMatrixWorld(true)
        const box=new T.Box3()
        for(const id of ids) {
            const rec=partNodes.get(id)
            if(!rec)throw Error('Missing part '+id)
            box.expandByObject(rec.obj)
        }
        const center=box.getCenter(v())
        const radius=box.getSize(v()).length()*.5
        const scalar=Math.max(1,1/camera.aspect)
        const distance=radius*scalar/Math.sin(camera.fov*Math.PI/360)*1.18
        controls.minDistance=Math.min(.015,Math.max(.0008,distance*.07))
        camera.near=Math.max(.000015,Math.min(.001,distance*.02))
        camera.updateProjectionMatrix()
        controls.target.copy(center)
        camera.position.copy(center).addScaledVector(v(...(cfg?.camOffset||[1,.7,.6])).normalize(),distance)
        controls.update()
        refresh()
    }
    function focus(key,ids) {
        const cfg=ISOLATE_PRESETS[key]
        if(!ids&&cfg)ids=cfg.parts||by(cfg.filter)
        if(!ids||!ids.length)throw Error('Missing selection '+key)
        if(envMode!=='studio')setEnv('studio')
        if(femMode!=='off')setFemMode('off')
        if(sliceAxis!=='off')setSliceAxis('off')
        if(isolateMode!=='all')exitIsolate(true)
        if(PHYS.action!=='idle'||animation)resetBeni()
        setExplode(0)
        closePartPopup()
        isolateMode=key
        isolatePartIds=new Set(ids)
        applyIsolateHighlightBtns(cfg?key:'')
        for(const id of ids) {
            const rec=partNodes.get(id)
            restore(rec)
            if(cfg?.offsets?.[id])rec.obj.position.add(v(...cfg.offsets[id]))
        }
        visibility()
        fit(ids,cfg)
        el('iso-banner-title').textContent=cfg?.label||partMap.get(ids[0]).zh_name
        const mass=ids.reduce((n,k)=>n+partMap.get(k).mass_g,0)
        el('iso-banner-meta').textContent=ids.length+' 个对象  ·  '+weight(mass)+'  ·  拖动旋转查看'
        el('iso-banner').classList.add('visible')
        el('val-eng-mode').textContent=cfg?key.toUpperCase():'单件'
    }
    function overview(silent) {
        if(isolatePartIds)for(const id of isolatePartIds)restore(partNodes.get(id))
        isolatePartIds=null
        isolateMode='all'
        applyIsolateHighlightBtns('all')
        el('iso-banner').classList.remove('visible')
        el('val-eng-mode').textContent='整机'
        visibility()
        if(!silent&&envMode==='studio')frameCameraOnBeni()
    }
    function weight(n) {
        if(!Number.isFinite(n))return '质量待核'
        return n<.01?(n*1000).toLocaleString('zh-CN',{maximumSignificantDigits:3})+' mg':n.toLocaleString('zh-CN',{maximumFractionDigits:3})+' g'
    }
    function find() {
        const query=el('part-lookup').value.trim().toLowerCase().split(/\s+/).filter(Boolean)
        const root=el('part-list')
        const group=el('assembly-group').value
        const set=book.parts.filter(m=>(group==='*'||m.top_module===group)&&query.every(q=>m.searchText.includes(q)))
        root.replaceChildren()
        const fragment=document.createDocumentFragment()
        for(const m of set){
            const op=new Option(m.zh_name+'  ·  '+m.id,m.id)
            op.title=m.id
            fragment.appendChild(op)
        }
        root.appendChild(fragment)
        el('part-result').textContent=set.length.toLocaleString('en-US')+' 项'
        el('focus-part').disabled=el('info-part').disabled=!set.length
        if(set.length)root.selectedIndex=0
    }
    function readPart(solo) {
        const pid=el('part-list').value
        if(!pid)return
        if(solo)focus('custom_'+pid,[pid])
        selectPart(pid)
    }
    function buildList() {
        const names=Array.from(new Set(book.parts.map(r=>r.top_module))).sort()
        const desc=['机身外壳','电池与保护','主架与电池仓','躯干电气','头部云台','髋部驱动','左轮腿','右轮腿']
        names.forEach((k,i)=>el('assembly-group').add(new Option(desc[i]+'  ·  '+book.parts.filter(r=>r.top_module===k).length,k)))
        for(const m of book.parts)m.searchText=[m.id,m.zh_name,m.material_key,m.material_std,m.cmf.label,m.mount,m.mfg_process,m.surface_finish,m.card,m.device,m.detail?.label,m.identification?.package].join(' ').toLowerCase()
        el('part-list').addEventListener('dblclick',()=>readPart(true))
        el('part-lookup').addEventListener('keydown',e=>{if(e.key==='Enter')readPart(true)})
        find()
    }
    function configure() {
        if(partNodes.size!==book.part_count||groups.size!==Object.keys(drive.groups).length)throw Error('Incomplete product assembly')
        if(Array.from(partMap.keys()).some(k=>!partNodes.has(k)))throw Error('Unbound component')
        el('node-count').textContent=partNodes.size.toLocaleString('en-US')+' OBJECTS'
        el('cmf-count').textContent=book.material_count+' FINISHES'
        el('model-stats').replaceChildren()
        const report=[
            ['标准轮方案',weight(book.cad_mass_std_wheels_g)],
            ['官方整机',weight(book.official_mass_g)],
            ['工程模型',book.shapes['Part::Feature'].toLocaleString('en-US')+' 个实体对象'],
            ['网格特征',book.shapes['Mesh::Feature']+' 个'],
            ['工程板卡',book.board_count+' 块']
        ]
        for(const [caption,value] of report) {
            const row=document.createElement('div')
            const result=document.createElement('strong')
            result.textContent=value
            row.append(caption,result)
            el('model-stats').appendChild(row)
        }
        buildList()
        service()
        visibility()
        frameCameraOnBeni()
        refresh()
    }
    function projection() {
        camera.fov=envMode==='studio'?23.5:42
        camera.near=envMode==='studio'?.0012:.01
        camera.updateProjectionMatrix()
        controls.minDistance=envMode==='studio'?.035:.14
        if(envMode!=='studio')return
        const e=explodeFactor
        const long=ease(e,0,.86)
        const wide=Math.min(1,camera.aspect/1.2)
        const distance=(.79+.95*long)/wide
        controls.target.set(PHYS.x-.008-.05*long,.108+e*.021,PHYS.z)
        camera.position.copy(controls.target).addScaledVector(v(.86-.20*long,.205+.34*long,.554+.13*long).normalize(),distance)
        refresh()
    }
    function stop() {
        animation=null
        lock=null
        PHYS.clearance=0
        floorInk.markStrip.value.forEach(s=>s.set(0,-1,0))
        el('motion-meter').hidden=true
        refresh()
    }
    function readyForClip() {
        if(envMode!=='studio')setEnv('studio')
        if(isolateMode!=='all')exitIsolate(true)
        if(femMode!=='off')setFemMode('off')
        if(sliceAxis!=='off')setSliceAxis('off')
        if(explodeFactor>0)setExplode(0)
        closePartPopup()
    }
    function wheel(type) {
        if(wheelType!==type&&animation)resetBeni()
        wheelType=type
        floorInk.markMap.value=type==='std'?rubber.Standard:rubber.OffRoad
        floorInk.treadCenter.value=type==='std'?.0966:.099
        floorInk.treadRadius.value=wheelRadiusM()
        el('whl-std').classList.toggle('active',type==='std')
        el('whl-off').classList.toggle('active',type==='offroad')
        el('act-sprint').lastElementChild.textContent=type==='std'?'8 m/s 冲刺':'5 m/s 越野'
        if(envMode==='studio'&&PHYS.action==='idle') {
            PHYS.y=legVerticalDrop(PHYS.l1,PHYS.l2)
            beniContainer.position.y=PHYS.y
        }
        visibility()
    }
    function explode(raw) {
        if(envMode!=='studio'&&+raw!==0)setEnv('studio')
        if(isolateMode!=='all')exitIsolate(true)
        if(femMode!=='off'&&+raw!==0)setFemMode('off')
        if(+raw!==0&&animation)resetBeni()
        if(+raw!==0&&PHYS.action!=='idle')resetBeni()
        const stage=T.MathUtils.clamp(+raw/100,0,1)
        if(stage>0&&!explodeFactor) {
            PHYS.headYaw=manualYawDeg=0
            el('rng-yaw').value=0
            el('val-yaw').textContent='0°'
            articulate()
            lock={target:controls.target.clone(),offset:camera.position.clone().sub(controls.target)}
        }
        el('rng-explode').value=raw
        el('val-explode').textContent=raw+'%'
        explodeFactor=stage
        spread(stage)
        if(lock){
            const f=ease(stage,.02,.87)
            controls.target.copy(lock.target).add(v(-.062*f,.030*f,0))
            camera.position.copy(controls.target).addScaledVector(lock.offset,1+1.96*f)
            controls.update()
        }
        if(!stage)lock=null
    }
    function sample(clip,now) {
        const p=T.MathUtils.clamp(now/clip.end,0,1)*(clip.values.length-1)
        const i=Math.floor(p)
        const a=clip.values[i]
        const b=clip.values[Math.min(i+1,clip.values.length-1)]
        return a.map((value,n)=>value+(p-i)*(b[n]-value))
    }
    function combine(sequence) {
        let prev=null
        let time=0
        const parts=[]
        const marks=[]
        const radius=wheelRadiusM()
        for(const name of sequence) {
            const clip=rig.clips[name]
            const first=clip.values[0]
            const last=clip.values[clip.values.length-1]
            const dx=prev?prev[0]-first[0]:-first[7]
            const turn=prev?prev[5]-first[5]:-first[5]
            prev=last.slice()
            prev[0]+=dx
            prev[5]+=turn
            if(!name.startsWith('contact')) {
                let band=null
                for(const row of clip.values) {
                    if(row[1]>radius+.0001) {band=null; continue}
                    if(band)band[1]=row[0]+dx
                    else {
                        band=[row[0]+dx,row[0]+dx,row[0]+dx+radius*(row[5]+turn)]
                        marks.push(band)
                    }
                }
            }
            parts.push({name,clip,dx,turn,begin:time,end:time+clip.end})
            time+=clip.end
        }
        return {parts,time,marks}
    }
    function start(action) {
        if(!['full_demo','idle','jump','sprint','eco','recover','unfold','fold'].includes(action))return false
        if(action==='idle'&&envMode!=='studio')return false
        readyForClip()
        resetBeni()
        if(action==='idle')return true
        const off=wheelType==='offroad'
        let key=action
        if(off&&action==='sprint')key='rugged'
        else if(off&&action==='recover')key='ruggedRecover'
        else if(off)wheel('std')
        const reverse=key==='fold'
        if(reverse)key='unfold'
        const seq=key==='full_demo'?[...rig.sequence.unfold,...rig.sequence.sprint,...rig.sequence.jump,...rig.sequence.recover]:rig.sequence[key]
        const {parts,time,marks}=combine(seq)
        animation={parts,time,marks,reverse,elapsed:0,paused:false,base:camera.position.clone().sub(controls.target)}
        PHYS.action=action
        PHYS.t=0
        highlightActionBtn(action)
        if(key==='rugged')el('val-act').textContent='越野轮 · 5 m/s'
        el('motion-meter').hidden=false
        el('motion-toggle').textContent='暂停'
        el('motion-range').value=0
        poseAt(0)
        return true
    }
    function poseAt(t) {
        const x=animation
        if(!x)return
        x.elapsed=Math.max(0,Math.min(t,x.time))
        const now=x.reverse?x.time-x.elapsed:x.elapsed
        const part=x.parts.find(a=>a.end>=now)||x.parts[x.parts.length-1]
        const q=sample(part.clip,now-part.begin)
        paint(x,q,part.dx)
        const sign=x.reverse?-1:1
        const gap=Math.max(0,q[1]-wheelRadiusM())
        const thigh=q[2]+q[3],shin=thigh+q[4]
        const center=q[0]+part.dx+.07*Math.cos(thigh)-.075*Math.sin(shin)
        const level=gap+wheelRadiusM()+.07*Math.sin(thigh)+.075*Math.cos(shin)
        Object.assign(PHYS,{
            t:x.elapsed,x:center,y:level+(wheelType==='std'?.00000234:.00000297),z:0,pitch:q[2],roll:0,yaw:0,
            vx:q[6]*sign,l1:q[3],l2:q[4],wheelAngle:q[5]+part.turn-q[2],
            clearance:gap,grounded:gap<.00008
        })
        service()
        const f=part.name.startsWith('contact03')?1:0
        const rel=part.name==='take20_trace'||part.name==='eco05_trace'
        const lead=Math.min(.035,Math.max(-.01,PHYS.vx*.007))
        const above=rel?.115+.61*gap:.11+f*(PHYS.y-.1079)*.31
        const offset=camera.position.clone().sub(controls.target)
        const scale=rel?1+.46*ease(gap,0,.25):1
        const speed=rel||f?0:Math.max(0,PHYS.vx)
        controls.target.set(PHYS.x+lead-.008,above,0)
        const zoom=scale+.08*f+.05*speed
        if(!x.frame){offset.copy(x.base);x.frame=1}
        camera.position.copy(controls.target).addScaledVector(offset,zoom/x.frame)
        x.frame=zoom
        PHYS.prevX=PHYS.x
        PHYS.prevY=PHYS.y
        el('motion-range').value=Math.round(10000*x.elapsed/x.time)
        el('motion-status').textContent=x.elapsed.toFixed(2)+' / '+x.time.toFixed(2)+' s'
        if(x.elapsed>=x.time) {
            x.paused=true
            el('motion-toggle').textContent='重播'
            el('val-act').textContent='演示结束'
        }
        refresh()
    }
    function service() {
        beniContainer.position.set(PHYS.x,PHYS.y,PHYS.z)
        beniContainer.rotation.set(PHYS.roll,PHYS.yaw,PHYS.pitch)
        articulate()
        const spd=PHYS.vx
        el('hud-speed').textContent=spd.toFixed(1)+' m/s · '+(spd*3.6).toFixed(1)+' km/h'
        el('hud-height').textContent=Math.round(1000*(PHYS.clearance||0))+' mm'
        el('hud-joints').textContent=[PHYS.l1,PHYS.l2,PHYS.headYaw].map(n=>Math.round(n*180/Math.PI)+'°').join(' / ')
        if(sliceAxis!=='off'&&animation)updateClippingPlane()
    }
    function update(dt) {
        if(envMode!=='studio')return false
        if(animation) {
            const gap=T.MathUtils.degToRad(manualYawDeg)-PHYS.headYaw
            PHYS.headYaw+=T.MathUtils.clamp(gap,-5*dt,5*dt)
            if(!animation.paused)poseAt(animation.elapsed+dt)
            else if(Math.abs(gap)>.000001){service();refresh()}
        } else if(PHYS.action==='idle') {
            const yaw=explodeFactor?0:T.MathUtils.degToRad(manualYawDeg)
            const gap=yaw-PHYS.headYaw
            if(Math.abs(gap)>.000001) {
                PHYS.headYaw+=T.MathUtils.clamp(gap,-5*dt,5*dt)
                refresh()
            }
        }else return false
        return true
    }
    function toggleMotion() {
        if(!animation)return
        if(animation.elapsed>=animation.time)poseAt(0)
        animation.paused=!animation.paused
        el('motion-toggle').textContent=animation.paused?'继续':'暂停'
        el('val-act').textContent=ACTION_NAMES[PHYS.action]
    }
    function scrub(u) {
        if(!animation)return
        animation.paused=true
        el('motion-toggle').textContent='继续'
        poseAt(u*animation.time)
    }
    function wantsFrame() {
        return dirty||envMode!=='studio'||(animation&&!animation.paused)
    }
    function rendered() {
        dirty=false
    }
    return {projection,setup,lighting,register,configure,articulate,spread,explode,refresh,touch,visibility,weight,focus,overview,find,readPart,toggleFamily,update,wheel,start,stop,scrub,toggleMotion,wantsFrame,rendered,
        get active(){return animation},
        get visible(){return total}}
})()
