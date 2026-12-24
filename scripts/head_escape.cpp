#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <queue>
#include <vector>
#include <array>
using namespace std;
using slot=int16_t;
const int F=20;
double line,space,via;
int nx,ny,nz,sz,plane,total,sx,sy;
vector<slot> traceStop,drillStop;
vector<int> score,parent,dirty;
using entry=array<int,3>;
void mark(slot &into,int n){
    if(!into||into==n)into=n;
    else into=-1;
}
bool blocked(slot item,int n){return item && item!=n;}
int ux(int h){return h%nx;}
int uy(int h){return h%plane/nx;}
int uz(int h){return h/plane;}
int id(int x,int y,int l){return l*plane+nx*(y+sy)+x+sx;}
double sq(double a){return a*a;}
void stamp(int n,int z,double x,double y,double w,double h,int cir,double pad=0.){
    double a=line*.5+space+pad,b=via*.5+space+pad;
    int u=int(floor((x-w*.5-b)*F)),v=int(ceil((x+w*.5+b)*F));
    int p=int(floor((y-h*.5-b)*F)),q=int(ceil((y+h*.5+b)*F));
    for(int i=u;i<=v;i++)for(int j=p;j<=q;j++){
        int k=id(i,j,z);
        if(k<0||k>=total||i+sx<0||i+sx>=nx||j+sy<0||j+sy>=ny)continue;
        double dx=abs(i*1./F-x),dy=abs(j*1./F-y);
        double r=cir?w*.5:0.;
        double dd=cir?sq(dx)+sq(dy):sq(max(0.,dx-w*.5))+sq(max(0.,dy-h*.5));
        if(dd<sq(a+r)-1e-10)mark(traceStop[k],n);
        if(dd<sq(b+r)-1e-10)mark(drillStop[k],n);
    }
}
void tag(int n,int k,double diam){
    stamp(n,uz(k),(ux(k)-sx)*1./F,(uy(k)-sy)*1./F,diam,diam,1,.008);
}
int dist(int x,int y,int a,int b){
    int dx=abs(a-x),dy=abs(b-y);
    return 10*max(dx,dy)+4*min(dx,dy);
}
bool route(int n,int a,int b,int priority,int limit){
    if(blocked(traceStop[a],n)||blocked(traceStop[b],n)){cerr<<"blocked "<<n<<" "<<traceStop[a]<<" "<<traceStop[b]<<"\n";return false;}
    priority_queue<entry,vector<entry>,greater<entry>>q;
    for(int k:dirty)score[k]=100000000;
    dirty.clear();
    q.push({0,0,a});score[a]=0;dirty.push_back(a);parent[a]=-1;
    int x0=ux(b),y0=uy(b);
    int tried=0;
    while(!q.empty()){
        auto top=q.top();q.pop();
        int p=top[2];
        if(top[1]!=score[p])continue;
        if(p==b)break;
        if(++tried>limit)return false;
        int layer=uz(p);
        auto step=[&](int v,int w){
            if(blocked(traceStop[v],n))return;
            if(score[v]<=score[p]+w)return;
            if(score[v]>90000000)dirty.push_back(v);
            score[v]=score[p]+w;
            parent[v]=p;
            int viaCost=priority==0?188:priority==1?139:85;
            int estimate=dist(ux(v),uy(v),x0,y0);
            q.push({score[v]+estimate*(priority==0?11:13)/10+(uz(b)!=uz(v)?viaCost:0),score[v],v});
        };
        for(int dir:{1,-1,nx,-nx,nx+1,nx-1,1-nx,-1-nx}){
            int v=p+dir;
            int cost=(abs(dir)==1||abs(dir)==nx)?10:14;
            if(p!=a && (p-parent[p])!=dir)cost+=priority==0?28:16;
            if(priority==1 && layer!=0 && layer!=nz-1)cost+=1;
            step(v,cost);
        }
        if(!blocked(drillStop[p],n)){
            for(int direction:{-plane,plane}){
                for(int v=p+direction;v>=0&&v<total&&!blocked(drillStop[v],n);v+=direction){
                    step(v,(priority==0?188:priority==1?139:85)+abs(uz(v)-layer)*(priority==0?43:24));
                }
            }
        }
    }
    if(score[b]>90000000)return false;
    vector<int> pts;
    for(int p=b;p!=-1;p=parent[p])pts.push_back(p);
    reverse(pts.begin(),pts.end());
    int m=pts.size();
    cout<<n;
    for(int i=0;i<m;i++){
        int k=pts[i];
        if(i==0||i==m-1||pts[i]-pts[i-1]!=pts[i+1]-pts[i])
            cout<<" "<<ux(k)-sx<<","<<uy(k)-sy<<","<<uz(k);
        tag(n,k,line);
        if(i>0&&uz(pts[i-1])!=uz(k)){
            for(int s=min(k,pts[i-1]);s<=max(k,pts[i-1]);s+=plane){
                tag(n,s,via);
                for(int z=-4;z<=4;z++)for(int w=-4;w<=4;w++)if((z||w)&&(z*z+w*w)<16)drillStop[s+z*nx+w]=-1;
            }
        }
    }
    cout<<"\n";
    return true;
}
int main(){
    ios::sync_with_stdio(false);
    cin>>nx>>ny>>nz>>line>>space>>via;
    if(nx<20||ny<20||nx>1551||ny>1551||nz<2||nz>12)return 1;
    plane=nx*ny;total=plane*nz;sx=nx/2;sy=ny/2;
    traceStop.resize(total);drillStop.resize(total);
    score.assign(total,100000000);parent.resize(total);
    string file;
    cin>>file;
    FILE* mask=fopen(file.c_str(),"rb");
    if(!mask)return 3;
    vector<uint8_t> ok(plane);
    if(fread(ok.data(),1,plane,mask)!=(size_t)plane)return 4;
    fclose(mask);
    for(int k=0;k<plane;k++){
        if((k%nx<2||k/nx<2||k%nx>=nx-2||k/nx>=ny-2)&&ok[k])return 5;
        if(!ok[k])for(int l=0;l<nz;l++)traceStop[l*plane+k]=drillStop[l*plane+k]=-1;
    }
    int np;
    cin>>np;
    for(int k=0;k<np;k++){
        int n,l,h,c;
        double x,y,w,d;
        cin>>n>>l>>h>>x>>y>>w>>d>>c;
        if(!n||l<0||h>=nz||!cin)return 6;
        for(int z=l;z<=h;z++)stamp(n,z,x,y,w,d,c,.008);
    }
    int ns;
    cin>>ns;
    for(int k=0;k<ns;k++){
        int n,x,y,z,a,b,c,f;
        cin>>n>>x>>y>>z>>a>>b>>c>>f;
        if(!cin)return 8;
        int t=id(x,y,z),u=id(a,b,c);
        if(t<0||t>=total||u<0||u>=total)return 7;
        if(t==u){cout<<n<<" "<<x<<","<<y<<","<<z<<"\n";continue;}
        if(!route(n,t,u,f,275000))cerr<<"miss "<<k<<" "<<n<<" "<<x<<","<<y<<","<<z<<" "<<a<<","<<b<<","<<c<<"\n";
    }
    return 0;
}
