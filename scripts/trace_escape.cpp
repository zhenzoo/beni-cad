#include <bits/stdc++.h>
using namespace std;
#ifndef GRID
#define GRID 481
#endif
const int W=GRID,T=W*W,L=6,N=T*L,I=1e8,S=(W-1)/2;
double outer=14.49,inner=0,hx=0,hy=0,rad=0;
int d[N],prevs[N],n0,layer[T],okv[T];
bool blk[N],vblock[T],hole[N];
bool both=false,smd=false;
float clearance[T];
struct Rect{int n,l;double x,y,a,b;};
struct Route{int n,l;double w;vector<int>pts;};
vector<Rect>pads;
vector<Route>wires;
int id(double x,double y,int l=0){return round(x*10)+S+(round(y*10)+S)*W+l*T;}
double xx(int p){return (p%W-S)*.1;}
double yy(int p){return (p%T/W-S)*.1;}
void stamp(double x,double y,int l,double a,double b,double r,double vr){
 int z=int(ceil((a+vr)*10))+2,t=int(ceil((b+vr)*10))+2;
 int base=id(x,y);
 for(int u=-z;u<=z;u++)for(int v=-t;v<=t;v++){
  int p=base+u+v*W;
  if(p<0 || p>=T)continue;
  double du=max(0.,abs(xx(p)-x)-a),dv=max(0.,abs(yy(p)-y)-b),q=du*du+dv*dv;
  if(q<r*r)blk[p+l*T]=1;
  if(q<vr*vr){vblock[p]=1;hole[p+l*T]=1;}
 }
}
void prep(int n,double r){
 memset(okv,0,sizeof okv);
 memset(blk,0,sizeof blk);
 memset(vblock,0,sizeof vblock);
 if(both)memset(hole,0,sizeof hole);
 for(int p=0;p<T;p++){
  if(both){
   if(clearance[p]<r)for(int l=0;l<L;l++)blk[p+l*T]=1;
   if(clearance[p]<.15){vblock[p]=1;for(int l=0;l<L;l++)hole[p+l*T]=1;}
   continue;
  }
  if(hx>0){
   double a=abs(xx(p))-(hx-rad),b=abs(yy(p))-(hy-rad);
   double h=max(a,b)<0?max(a,b):sqrt(pow(max(0.,a),2)+pow(max(0.,b),2));
   if(h>rad-r)for(int l=0;l<L;l++)blk[p+l*T]=1;
   if(h>rad-.24)vblock[p]=1;
   continue;
  }
  double q=xx(p)*xx(p)+yy(p)*yy(p);
  if(q>(outer-r)*(outer-r)||(inner>0&&q<(inner+r)*(inner+r)))for(int l=0;l<L;l++)blk[p+l*T]=1;
  if(q>(outer-.24)*(outer-.24)||(inner>0&&q<(inner+.24)*(inner+.24)))vblock[p]=1;
 }
 for(auto &p:pads)if(p.n!=n){
  stamp(p.x,p.y,p.l,p.a*.5,p.b*.5,r+.129,both?.227:smd?.228:.302);
  if(!both)for(int l=0;l<L;l++)stamp(xx(id(p.x,p.y)),yy(id(p.x,p.y)),l,0,0,r+(smd?.237:.297),smd?.357:.471);
 }
 if(smd)for(double x:{1.98,.20,-1.94})for(int l=0;l<L;l++)stamp(x,11.84,l,0,0,l==0?0:r+.478,.643);
 for(auto &w:wires)for(int p:w.pts){
  if(w.n==n){if(w.l<0){stamp(xx(p),yy(p),0,0,0,0,both?.27:smd?.311:.41);okv[p%T]=1;}continue;}
  if(w.l<0){for(int l=0;l<L;l++)stamp(xx(p),yy(p),l,0,0,r+(both?.243:smd?.231:.308),both?.363:smd?.333:.483);}
  else stamp(xx(p),yy(p),w.l,0,0,r+w.w*.5+.132,(both?.245:smd?.238:.313)+w.w*.5);
 }
}
int cost(int a,int b){
 int x=abs(a%W-b%W),y=abs(a%T/W-b%T/W);
 return max(x,y)*10+min(x,y)*4+(a/T==b/T?0:180);
}
bool solve(int n,int a,int b,double w){
 prep(n,w*.5);
 if(blk[a]||blk[b]){if(w<=.125)cerr<<"blocked "<<n<<" "<<blk[a]<<" "<<blk[b]<<"\n";return false;}
 priority_queue<array<int,3>>pq;
 fill(d,d+N,I);
 prevs[a]=-1;d[a]=0;pq.push({-cost(a,b),0,a});
 while(!pq.empty()){
  auto u=pq.top();pq.pop();
  int p=u[2];
  if(u[1]!=d[p])continue;
  if(p==b)break;
  auto step=[&](int j,int c){
   if(j<0||j>=N||blk[j]||d[j]<=d[p]+c)return;
   d[j]=d[p]+c;prevs[j]=p;
   pq.push({-d[j]-cost(j,b),d[j],j});
  };
  for(int i:{1,-1,W,-W,W-1,1-W,W+1,-1-W}){
   int z=(abs(i)==1||abs(i)==W)?10:14;
   if(p!=a&&p-prevs[p]!=i)z+=34;
   step(p+i,z+(p<T||both&&p/T==5?0:1));
  }
  if(both){
   if(!hole[p])for(int s:{-1,1}){
    for(int j=p+s*T;j>=0&&j<N&&!hole[j];j+=s*T)step(j,105+28*abs(j/T-p/T));
   }
  }else if(okv[p%T]||!vblock[p%T])for(int l=0;l<L;l++)if(p/T!=l)step(p%T+l*T,okv[p%T]?116:214);
 }
 if(d[b]==I)return false;
 vector<int>pts;
 for(int p=b;p>=0;p=prevs[p])pts.push_back(p);
 reverse(pts.begin(),pts.end());
 int m=pts.size();
 for(int i=0;i<m;){
  int j=i;
  while(j+1<m&&pts[j+1]/T==pts[i]/T)j++;
  wires.push_back({n,pts[i]/T,w,vector<int>(pts.begin()+i,pts.begin()+j+1)});
  if(j+1<m){
   if(both){
    int a=pts[j]/T,b=pts[j+1]/T;
    for(int l=min(a,b);l<=max(a,b);l++)wires.push_back({n,l,.234,{pts[j]%T+l*T}});
   }else wires.push_back({n,-1,.36,{pts[j]}});
  }
  i=j+1;
 }
 cout<<n<<" "<<w;
 for(int i=0;i<m;i++)if(!i||i+1==m||pts[i]-pts[i-1]!=pts[i+1]-pts[i])cout<<" "<<xx(pts[i])<<","<<yy(pts[i])<<","<<pts[i]/T;
 cout<<"\n";
 return true;
}
int main(int argc,char** argv){
 smd=argc==4 && string(argv[3])=="smd";
 if(argc>1)outer=stod(argv[1]);
 if(argc>2)inner=stod(argv[2]);
 if(argc>5){
  hx=stod(argv[3]);hy=stod(argv[4]);rad=stod(argv[5]);
  if(max(hx,hy)*10>=S-2||min(hx,hy)<=rad||rad<0)return 3;
 }
 if(argc>=7){
  both=true;
  ifstream mesh(argv[6],ios::binary);
  if(!mesh.read(reinterpret_cast<char*>(clearance),sizeof clearance))return 7;
  for(int a=0;a<W;a++)if(max({clearance[a],clearance[a*W],clearance[(W-1)*W+a],clearance[a*W+W-1]})>0)return 8;
 }
 ios::sync_with_stdio(false);
 int q;cin>>q;
 for(int k=0;k<q;k++){
  Rect p;cin>>p.n>>p.l>>p.x>>p.y>>p.a>>p.b;pads.push_back(p);
 }
 int n;double x,y,u,v,w;
 int face1=0,face2=0;
 while(cin>>n>>x>>y>>u>>v>>w){
  if(both&&!(cin>>face1>>face2))return 9;
  if(w<0.){
   int start=id(x,y),end=id(u,v);
   if(start==end||abs(x-u)>.0001&&abs(y-v)>.0001)return 5;
   int stride=start%W==end%W?W:1;
   if(start>end)stride=-stride;
   vector<int> path;
   for(int p=start;p!=end;p+=stride)path.push_back(p);
   path.push_back(end);
   if(face1!=0)for(auto &p:path)p+=face1*T;
   wires.push_back({n,face1,-w,path});
   wires.push_back({n,-1,.36,{end}});
   continue;
  }
  if(max({abs(x),abs(y),abs(u),abs(v)})*10>=S-2)return 4;
  int a=id(x,y,face1),b=id(u,v,face2);
  bool ok=solve(n,a,b,w);
  if(!ok&&w>.22&&inner==0)ok=solve(n,a,b,.22);
  if(!ok&&w>.124&&inner==0)ok=solve(n,a,b,.124);
  if(!ok&&smd)ok=solve(n,a,b,.104);
  if(!ok)cerr<<"unrouted "<<n<<" "<<x<<" "<<y<<" "<<u<<" "<<v<<"\n";
 }
}
