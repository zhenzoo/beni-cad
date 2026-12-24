MODEL_VERT="""#version 430
in vec3 in_pos;
in vec3 in_normal;
in vec2 in_uv;
in float in_id;
uniform sampler2D parts;
uniform mat4 projection;
out vec3 pos;
out vec3 nrm;
out vec2 uv;
out vec3 obj;
flat out vec4 base;
flat out vec4 coat;
flat out vec4 accent;
flat out vec4 flags;
flat out float identity;
void main() {
    int k=int(in_id+.5);
    mat4 xf=mat4(texelFetch(parts,ivec2(0,k),0),texelFetch(parts,ivec2(1,k),0),
                 texelFetch(parts,ivec2(2,k),0),texelFetch(parts,ivec2(3,k),0));
    base=texelFetch(parts,ivec2(4,k),0);
    coat=texelFetch(parts,ivec2(5,k),0);
    accent=texelFetch(parts,ivec2(6,k),0);
    flags=texelFetch(parts,ivec2(7,k),0);
    identity=in_id;
    obj=in_pos;
    pos=(xf*vec4(in_pos,1.)).xyz;
    gl_Position=projection*vec4(pos,1.);
    nrm=mat3(xf)*in_normal;
    uv=in_uv;
}
"""

MODEL_FRAG="""#version 430
uniform sampler2D art;
uniform vec3 eye;
uniform vec3 L;
uniform vec3 U;
uniform vec3 F;
uniform vec3 lamp;
in vec3 pos;
in vec3 obj;
in vec3 nrm;
in vec2 uv;
flat in vec4 base;
flat in vec4 coat;
flat in vec4 accent;
flat in vec4 flags;
flat in float identity;
layout(location=0) out vec4 radiance;
layout(location=1) out vec4 detail;

float sat(float x){return clamp(x,0.,1.);}
float hash31(vec3 p){
    vec3 a=fract(p*.1031);
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float sheen(vec3 R,vec3 A,float width,float height,float blur){
    vec3 v=normalize(A);
    vec3 x=normalize(cross(vec3(0.,0.,1.),v));
    vec3 y=cross(v,x);
    float m=max(.02,dot(R,v));
    vec2 q=abs(vec2(dot(R,x),dot(R,y))/m)-vec2(width,height);
    return smoothstep(0.,.2,m)*(1.-smoothstep(-blur,blur,q.x))*(1.-smoothstep(-blur,blur,q.y));
}
vec3 spectral(float x){
    vec3 navy=vec3(.025,.15,.33);
    vec3 blue=vec3(.06,.55,.7);
    vec3 gold=vec3(1.,.76,.23);
    vec3 verm=vec3(.96,.19,.082);
    return mix(mix(navy,blue,smoothstep(0.,.34,x)),mix(gold,verm,smoothstep(.72,1.,x)),smoothstep(.34,.72,x));
}
void main(){
    vec3 V=normalize(eye-pos);
    vec3 N=normalize(nrm);
    if(dot(N,V)<0.)N=-N;
    float metal=coat.x;
    float r=clamp(coat.y,.045,.95);
    float fres=pow(1.-sat(dot(N,V)),3.);
    float grain=(hash31(floor(obj*9.))-.5)*min(1.,.27/max(.04,length(fwidth(obj))))*coat.w;
    vec3 paint=base.rgb;
    if(uv.x>0. && flags.z<.5)paint=pow(max(texture(art,uv).rgb,vec3(0.)),vec3(2.2));
    if(flags.z>.5 && flags.z<1.5)paint=pow(spectral(clamp(uv.x,0.,1.)),vec3(2.2));
    vec3 K=normalize(lamp);
    vec3 S=normalize(-.6*L-.76*F+vec3(0.,0.,.55));
    vec3 B=normalize(.86*L-.5*F+vec3(0.,0.,.89));
    vec3 R=reflect(-V,N);
    vec3 diff=vec3(.123,.147,.175)+vec3(.14,.152,.176)*N.z*.7;
    diff+=vec3(.79,.765,.714)*max(0.,dot(N,K));
    diff+=vec3(.14,.16,.186)*max(0.,dot(N,L*.65+F*.65+U*.15));
    diff+=vec3(.27,.33,.39)*max(0.,dot(N,B));
    diff+=vec3(.082,.083,.084)*max(0.,-N.z);
    float size=r*r;
    vec3 env=vec3(.065,.083,.102)+vec3(.16)*sat(.5+.5*R.z);
    env+=vec3(1.,.97,.91)*2.4*sheen(R,K,.70,.42,.08+size*2.25);
    env+=vec3(.75,.88,1.)*1.3*sheen(R,S,.13,.81,.04+size*1.35);
    env+=vec3(.83,.93,1.)*2.4*sheen(R,B,.22,.62,.04+size*1.65);
    env+=vec3(1.,.94,.87)*1.35*sheen(R,vec3(.08,-.08,1.),.62,.16,.04+size*1.8);
    env+=vec3(.42,.59,.72)*pow(max(0.,dot(N,B)),4.)*.45;
    env*=1.12-.76*r;
    vec3 f0=mix(vec3(.033+coat.z*.034),paint,metal);
    vec3 spec=f0+fres*(vec3(1.)-f0)*(.49-.29*r);
    vec3 value=paint*diff*(1.-.68*metal)+env*spec;
    value+=vec3(.23,.35,.39)*fres*.12;
    value=mix(value,paint*(1.+.28*fres),flags.x);
    value*=1.+grain*.29;
    value*=mix(1.,smoothstep(-3.,8.,pos.z)*.45+.55,flags.y);
    value*=.88;
    vec3 hi=max(vec3(0.),value-vec3(.54));
    value=min(value,vec3(.54))+.46*(1.-exp(-hi/.46));
    vec3 c=pow(clamp(value,0.,1.),vec3(.454545));
    c=clamp((c-.245)*1.08+.227,0.,1.);
    float gray=dot(c,vec3(.23,.68,.09));
    vec3 marking=accent.rgb*(.39+.81*gray)+vec3(.19)*fres;
    c=mix(c,marking,accent.a);
    c=mix(c,vec3(gray)*vec3(.8,.91,.97),flags.w);
    radiance=vec4(c,base.w);
    detail=vec4(dot(N,L),dot(N,U),dot(N,F),dot(eye-pos,F));
}
"""

QUAD="""#version 430
out vec2 st;
void main(){
    vec2 v=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    st=v;
    gl_Position=vec4(v*2.-1.,0.,1.);
}
"""

MERGE="""#version 430
in vec2 st;
out vec4 outCol;
uniform sampler2D art0;
uniform sampler2D art1;
uniform sampler2D art2;
uniform sampler2D z0;
uniform sampler2D z1;
uniform sampler2D z2;
uniform vec2 px;
uniform float f;
uniform float fall;
uniform float exposure;
uniform vec3 L;
uniform vec3 U;
uniform vec3 F;
uniform vec3 eye;
uniform vec2 axis;
uniform vec3 leftWheel;
uniform vec3 rightWheel;
uniform vec3 shadows;
uniform vec4 floorMask;
uniform vec2 luma;
uniform vec3 fog;

float sq(float v){return v*v;}
float shadow(vec2 p,vec3 c){
    float h=max(0.,c.z);
    vec2 q=p-c.xy;
    return (.9*exp(-sq(q.x/(12.+h*.55))-sq(q.y/(17.+h*.64)))+.35*exp(-dot(q,q)/3100.))*exp(-h*.028);
}
vec3 studio(){
    vec3 ray=normalize(-F+L*(st.x-axis.x)/f+U*(st.y-axis.y)*.5625/f);
    vec3 result=fog+vec3(.025,.032,.041)*(1.-smoothstep(.1,.92,st.y));
    if(ray.z<-.001 && eye.z>floorMask.x){
        float t=(floorMask.x-eye.z)/ray.z;
        vec3 q=eye+ray*t;
        vec2 p=q.xy;
        vec2 r=(p-shadows.xy)/vec2(250.,255.);
        float spot=exp(-dot(r,r)*.88);
        float black=exp(-dot(r,r)*6.5)*.72*shadows.z;
        float AO=shadow(p,leftWheel)+shadow(p,rightWheel);
        vec3 floorCol=fog*.84+vec3(.265,.298,.328)*spot;
        floorCol+=vec3(.073,.079,.084)*exp(-sq((p.x+156.)/114.)-sq((p.y-36.)/130.));
        floorCol*=max(.18,1.-black*.57-AO*.61);
        float vis=floorMask.y*(1.-smoothstep(550.,1650.,t))*(1.-smoothstep(350.,810.,length(p)));
        result=mix(result,floorCol,vis);
    }
    result*=1.+.09*exp(-dot(st-axis,st-axis)*5.);
    return result;
}
const vec2 rays[14]=vec2[](vec2(1.,.12),vec2(-.32,.98),vec2(-.87,-.63),vec2(.51,-.91),vec2(2.68,.97),vec2(-1.7,2.16),vec2(-2.19,-1.42),vec2(2.3,-2.15),vec2(-.55,6.91),vec2(-5.93,-2.18),vec2(4.4,-5.12),vec2(8.2,2.41),vec2(-10.,7.),vec2(-3.7,-12.));
float ambient(sampler2D buf,vec4 spec){
    float center=spec.w;
    float slope=center*px.x/f;
    float scale=clamp(.51/max(.06,slope),1.1,3.);
    float oc=0.;
    vec3 normal=spec.xyz;
    for(int i=0;i<14;i++){
        vec2 step=rays[i]*scale;
        vec2 uv=st+step*px;
        vec4 nn=texture(buf,uv);
        if(nn.w==0.) continue;
        float depth=(center-nn.w)/slope;
        vec3 d=vec3(step,depth);
        float len=length(d);
        float angle=max(0.,dot(normal,d)/max(.1,len)-.12);
        oc+=angle*(1.-smoothstep(9.,130.,len));
    }
    return clamp(1.-oc*.084,.59,1.);
}
void swapLayer(inout vec4 a,inout vec4 b,inout float da,inout float db){
    if(da<db){vec4 q=a;a=b;b=q;float d=da;da=db;db=d;}
}
void main(){
    vec4 a=texture(art0,st),b=texture(art1,st),c=texture(art2,st);
    vec4 na=texture(z0,st),nb=texture(z1,st),nc=texture(z2,st);
    float da=a.a>.001?na.w:1e7;
    float db=b.a>.001?nb.w:1e7;
    float dc=c.a>.001?nc.w:1e7;
    if(a.a>.001)a.rgb*=ambient(z0,na);
    if(b.a>.001)b.rgb*=ambient(z1,nb);
    if(c.a>.001)c.rgb*=ambient(z2,nc);
    swapLayer(a,b,da,db);
    swapLayer(b,c,db,dc);
    swapLayer(a,b,da,db);
    vec3 result=mix(mix(mix(studio(),a.rgb,a.a),b.rgb,b.a),c.rgb,c.a);
    vec2 dif=(st-vec2(.56,.5))*vec2(1.,.78);
    result*=1.-fall*dot(dif,dif);
    result*=1.-luma.x*(1.-smoothstep(.08,luma.y,st.x));
    float nx=st.x/max(.05,floorMask.w);
    float veil=(.91-.11*smoothstep(0.,.65,nx))*(1.-smoothstep(.65,1.,nx))*floorMask.z;
    veil=max(veil,.13*(1.-smoothstep(.255,.384,st.x))*smoothstep(.81,.972,st.y));
    result=mix(result,vec3(.035,.067,.082),veil);
    outCol=vec4(result*exposure,1.);
}
"""

RESOLVE="""#version 430
in vec2 st;
out vec4 outCol;
uniform sampler2D picture;
uniform vec2 px;
uniform float aa;
float luma(vec3 rgb){return dot(rgb,vec3(.299,.587,.114));}
void main(){
    vec2 p=vec2(st.x,1.-st.y);
    vec3 c=texture(picture,p).rgb;
    vec3 nw=texture(picture,p+px*vec2(-.65,.65)).rgb;
    vec3 ne=texture(picture,p+px*vec2(.65,.65)).rgb;
    vec3 sw=texture(picture,p+px*vec2(-.65,-.65)).rgb;
    vec3 se=texture(picture,p+px*vec2(.65,-.65)).rgb;
    vec4 d=vec4(luma(nw),luma(ne),luma(sw),luma(se));
    vec2 dir=vec2(dot(d,vec4(-1.,-1.,1.,1.)),dot(d,vec4(-1.,1.,-1.,1.)));
    float lengthdir=length(dir);
    dir=dir/max(.08,lengthdir)*px;
    vec3 blur=(texture(picture,p+dir*.56).rgb+texture(picture,p-dir*.56).rgb)*.5;
    c=mix(c,blur,.72*smoothstep(.07,.32,lengthdir));
    c=mix(c,(nw+ne+sw+se)/4.,aa);
    outCol=vec4(c,1.);
}
"""
