#version 330
uniform sampler2D lightColor;
uniform sampler2D surfacePos;
uniform vec2 size;
uniform vec4 lens;
uniform mat3 projector;
uniform vec2 shadowRange;
uniform sampler2D mask;
uniform int quality;
uniform float contrast;
in vec2 uv;
out vec4 image;

float sampleNoise(vec2 f){
    return fract(52.982*fract(dot(f,vec2(.06711056,.00583715))));
}
float cavity(vec4 first,vec2 p){
    float px=(lens.x-first.w)/(size.y*lens.y*.5);
    float radius=min(10.,px*(quality<1?58.:107.));
    float seed=sampleNoise(p);
    float a=6.2831853*seed;
    vec2 turn=vec2(cos(a),sin(a));
    mat2 spin=mat2(-.73736888,.67549029,-.67549029,-.73736888);
    float d=0.;
    float ir=1./(radius*radius);
    vec2 view=(uv*2.-1.-lens.zw)*vec2(1.7777777,1.)/lens.y;
    const float near=.018;
    int steps=quality<1?14:quality==1?24:42;
    for(int i=0;i<steps;++i){
        turn=spin*turn;
        float u=(float(i)+.46+.42*seed)/float(steps);
        vec2 delta=round(turn*(1.15+radius/px*u*u));
        vec4 b=texelFetch(surfacePos,ivec2(p+delta),0);
        float dz=b.w-first.w;
        vec3 ray=vec3(delta*px-view*dz,dz);
        float len2=dot(ray,ray);
        float bias=max(px*.24,.009);
        float hemi=max(0.,(dot(ray,first.xyz)-bias)*inversesqrt(.000001+len2)-.074);
        float available=step(.1,dot(b.xyz,b.xyz));
        d+=hemi*available*max(0.,1.-len2*ir);
    }
    return max(.15,exp2(-4.64*d/float(steps)));
}

float shadow(vec4 a,vec2 p){
    vec2 ray=(uv*2.-1.-lens.zw)*vec2(1.7777777,1.)/lens.y;
    vec3 here=vec3((lens.x-a.w)*ray,a.w);
    vec3 dir=normalize(vec3(-.65,.87,.63));
    float facing=clamp(dot(a.xyz,dir),.0,1.);
    if(facing<.005) return 1.;
    vec3 pos=projector*(here+a.xyz*shadowRange.x*.00048);
    vec2 point=pos.xy*.5+.5;
    float seed=sampleNoise(p);
    vec2 turn=vec2(cos(seed*6.283),sin(seed*6.283));
    mat2 spin=mat2(-.73736888,.67549029,-.67549029,-.73736888);
    float blocked=0.;
    float z=.5+.5*pos.z-.000025;
    if(min(point.x,point.y)<.02 || max(point.x,point.y)>.98 || z<.0 || z>1.) return 1.;
    for(int i=0;i<13;i++){
        float radius=.73+float(i)*.42+.35*seed;
        vec2 s=point+turn*(radius/2048.);
        float h=z-texture(mask,s).x;
        float projected=radius*(shadowRange.x/2048.)/shadowRange.y;
        float threshold=projected*sqrt(max(0.,1.-facing*facing))/max(.1,facing);
        blocked+=smoothstep(threshold+.000015,threshold+.00033,h);
        turn=spin*turn;
    }
    return 1.-.53*blocked/13.*smoothstep(.0,.73,facing);
}

vec3 expose(vec3 c){
    c=max(vec3(.0003),c);
    vec3 s=max(vec3(0),c-.488);
    c=min(vec3(.488),c)+s/(1.+s*2.03);
    c=pow(c,vec3(contrast));
    return max(vec3(0.),1.055*pow(c,vec3(.416666667))-.055);
}

void main(){
    vec2 p=gl_FragCoord.xy;
    vec4 pix=texelFetch(lightColor,ivec2(p),0);
    float g=sampleNoise(floor(p)+79.)-.5;
    if(pix.w<.1){
        vec2 f=(uv-vec2(.53,.528))/vec2(.405,.558);
        vec3 paper=mix(vec3(243.,241.,237.),vec3(254.,253.,251.),exp(-1.32*dot(f,f)));
        image=vec4((paper+g*.93)/255.,1.);
        return;
    }
    vec4 hit=texelFetch(surfacePos,ivec2(p),0);
    float k=cavity(hit,p);
    vec3 color=expose(pix.rgb*k*shadow(hit,p));
    image=vec4(color+g/255.,1.);
}
