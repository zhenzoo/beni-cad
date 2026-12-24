#version 330
uniform vec3 color;
uniform vec4 mat;
uniform vec4 details;
uniform vec4 lens;
uniform float surface;
uniform sampler2D beltInk;
uniform vec4 radius;
uniform vec4 ringInfo;
uniform vec4 pinInfo;
uniform int finish;
uniform float travel;
in vec3 smoothNormal;
in vec3 local;
in vec3 vrel;
layout (location=0) out vec4 paint;
layout (location=1) out vec4 viewport;

vec3 random3(vec3 p){
    vec3 q=fract(p*vec3(.1031,.11369,.13787));
    q+=dot(q,q.yxz+19.19);
    return fract((q.xxy+q.yzz)*q.zyx)-.5;
}

float window(vec3 r,vec3 dir,float width,float height,float rough){
    vec3 right=normalize(cross(vec3(0.,1.,0.),dir));
    vec3 up=cross(dir,right);
    float z=dot(r,dir);
    vec2 ext=vec2(width,height);
    vec2 blur=.012+(.16+2.08*rough)*rough*vec2(1.,.87);
    vec2 pos=abs(vec2(dot(r,right),dot(r,up)));
    vec2 e=pos-ext*max(0.,z);
    vec2 flux=(1.-smoothstep(-blur,blur,e))*ext/(ext+blur*blur);
    return flux.x*flux.y*smoothstep(0.,.2,z);
}

vec3 studio(vec3 r,float rough){
    vec3 c=mix(vec3(.14,.13,.118),vec3(.39,.425,.49),.5+.5*r.y);
    c*=.54+.36*smoothstep(-.12,.18,abs(r.y-.082));
    c+=vec3(.37,.34,.32)*(1.-smoothstep(-.65,-.37,r.y));
    c+=vec3(2.2,2.10,1.98)*window(r,normalize(vec3(-.91,.83,.53)),.68,.522,rough);
    c+=vec3(1.32,1.41,1.53)*window(r,normalize(vec3(.94,.42,.19)),.235,1.32,rough);
    c+=vec3(2.03,2.06,2.16)*window(r,normalize(vec3(.08,.82,-.6)),1.35,.173,rough);
    c+=vec3(1.15,1.12,1.10)*window(r,normalize(vec3(-.95,.28,-.71)),.163,.87,rough);
    c+=vec3(.96,.88,.8)*window(r,normalize(vec3(.41,-.95,.63)),.79,.17,rough);
    c+=vec3(1.,.99,.98)*window(r,normalize(vec3(.16,.17,1.)),.49,.083,rough);
    return c;
}

float wrap(float a){return mod(a,6.28318530718);}

float ink(vec3 p){
    vec2 center=pinInfo.xy;
    vec2 v=p.xz;
    vec2 dv=v-center;
    float a=wrap(atan(v.y,v.x)-ringInfo.x);
    float b=wrap(atan(dv.y,dv.x)-ringInfo.y);
    float track=0.;
    float depth=0.;
    if(a*radius.x<=ringInfo.z){
        track=a*radius.x;
        depth=length(v)-radius.x;
    }else if(b*radius.y<=pinInfo.z){
        track=b*radius.y+pinInfo.w;
        depth=length(dv)-radius.y;
    }else{
        bool upper=v.y*center.x-v.x*center.y>0.;
        float angle=upper?ringInfo.x:ringInfo.y;
        vec2 n=vec2(cos(angle),sin(angle));
        vec2 base=upper?v-center:v;
        track=(upper?pinInfo.w+pinInfo.z:ringInfo.z)+dot(base,vec2(-n.y,n.x));
        depth=dot(base,n)-(upper?radius.y:radius.x);
    }
    float q=mod(track-travel-10.5,ringInfo.w*.333333333);
    vec2 uv=vec2(q/17.,.5+(abs(p.y)-radius.z)/radius.w);
    float k=texture(beltInk,uv).r;
    return q<17. && uv.y<1. && uv.y>0.?smoothstep(.68,.77,depth)*k:0.;
}

void main(){
    vec3 n=normalize(smoothNormal);
    vec3 v=normalize(vec3(0.,0.,lens.x)-vrel);
    n=dot(n,v)<0.?-n:n;
    vec3 coord=local/max(.001,mat.z);
    float px=max(length(dFdx(coord)),length(dFdy(coord)));
    vec3 grain=random3(floor(coord))*(1.-smoothstep(.68,2.4,px))+.17*random3(floor(coord*.51));
    float rnd=grain.x+.4*grain.y;
    float rough=clamp(mat.x+rnd*.1,.04,.94);
    float metal=mat.y;
    float slope=mat.w*.64;
    n=normalize(n+grain*slope);
    vec3 r=normalize(reflect(-v,n)+vec3(vrel.xy*.51,vrel.z*.18)/max(12.,lens.x*.54));
    vec3 diff=color*(1.+rnd*details.y);
    vec3 caseLight=vec3(.321,.314,.303)+vec3(.037,.04,.05)*n.y;
    caseLight+=vec3(.667,.62,.571)*max(0.,dot(n,normalize(vec3(-.65,.87,.63))));
    caseLight+=vec3(.21,.236,.263)*max(0.,dot(n,normalize(vec3(.912,.31,.26))));
    caseLight+=vec3(.33,.339,.37)*max(0.,dot(n,normalize(vec3(.40,.67,-.69))));
    caseLight+=vec3(.28,.25,.235)*max(0.,dot(n,normalize(vec3(-.37,.41,-.91))));
    caseLight+=vec3(.075,.07,.063)*max(0.,dot(n,normalize(vec3(-.38,-.926,.12))));
    vec3 f0=mix(vec3(.041),diff,metal);
    float cosv=clamp(dot(v,n),.0,1.);
    vec3 F=f0+(max(vec3(1.-rough),f0)-f0)*pow(1.-cosv,5.);
    vec3 strip=studio(r,rough);
    float fd=dot(vrel.xy,vec2(.664,.748))/max(10.,.29*lens.x);
    float gradient=clamp(.52+.34*fd,0.,1.);
    strip+=vec3(.39,.401,.428)*pow(max(.0,r.z),8.)*smoothstep(.23,.91,gradient);
    strip+=vec3(.116,.117,.111)*pow(max(.0,1.-abs(r.y-.15)),6.);
    vec3 spec=strip*F*(1.-.54*rough*rough);
    vec3 base=diff*caseLight*(1.-metal)*(1.-F);
    vec3 col=base+spec+vec3(details.x*.053)*studio(r,max(.10,rough*.6));
    if(finish==1){
        vec2 radial=local.xz-pinInfo.xy;
        vec2 delta=normalize(radial+vec2(.001));
        float cent=length(radial);
        float ring=sin(cent*93.)*.08*(1.-smoothstep(.015,.082,fwidth(cent)));
        float anisotropic=abs(dot(delta,normalize(vec2(.87,.46)+vrel.xy/lens.x)));
        float sweep=.56*pow(anisotropic,3.)+.13*pow(1.-anisotropic,3.5);
        float facet=smoothstep(.88,.97,abs(normalize(cross(dFdx(local),dFdy(local))).y));
        col+=diff*(sweep+.09+ring)*facet;
    }
    if(finish==2){
        float k=ink(local);
        col=mix(col,caseLight*vec3(.59,.571,.547),k*.92);
    }
    if(surface>0.) col+=surface*diff;
    paint=vec4(col,1.);
    viewport=vec4(n,vrel.z);
}
