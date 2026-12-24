#include <vector>
#include <algorithm>
#include <cmath>
#include <numeric>
#include <cstdint>
#ifdef _WIN32
#define OUT __declspec(dllexport)
#else
#define OUT
#endif
struct V{
    double p[3];
    double &operator[](int i){return p[i];}
    double operator[](int i)const{return p[i];}
    V operator-(const V& b) const{return {{p[0]-b[0],p[1]-b[1],p[2]-b[2]}};}
    double dot(const V& b) const{return p[0]*b[0]+p[1]*b[1]+p[2]*b[2];}
    V cross(const V& b) const{return {{p[1]*b[2]-p[2]*b[1],p[2]*b[0]-p[0]*b[2],p[0]*b[1]-p[1]*b[0]}};}
};
struct Tri{V a,b,c;};
struct Seg{V a,b;};
struct Bounds{
    int start=0,stop=0,first=0,second=0;
    V low={{1.e30,1.e30,1.e30}},high={{-1.e30,-1.e30,-1.e30}};
    void fit(const V& a){
        for(int j=0;j<3;j++){
            low[j]=std::min(low[j],a[j]);
            high[j]=std::max(high[j],a[j]);
        }
    }
};
struct Tree{
    const Tri* data;
    std::vector<int> seq;
    std::vector<Bounds> nodes;
    Tree(int n,const Tri*t):data(t),seq(n){
        std::iota(seq.begin(),seq.end(),0);build(0,n);
    }
    int build(int left,int right){
        Bounds b;
        auto idx=(int)nodes.size();
        nodes.emplace_back();
        for(int i=left;i<right;i++){
            auto &t=data[seq[i]];b.fit(t.a);b.fit(t.b);b.fit(t.c);
        }
        if(right-left<12){b.start=left;b.stop=right;}
        else{
            V w=b.high-b.low;
            int axis=w[1]>w[0]?1:0;if(w[2]>w[axis])axis=2;
            auto axis_sum=[&](const Tri &q){return q.a[axis]+q.b[axis]+q.c[axis];};
            int mid=(left+right)/2;
            std::nth_element(seq.begin()+left,seq.begin()+mid,seq.begin()+right,[&](int p,int q){return axis_sum(data[p])<axis_sum(data[q]);});
            b.first=build(left,mid);
            b.second=build(mid,right);
        }
        nodes[idx]=b;
        return idx;
    }
    void query(int id,V o,V d,int &hit,double &best){
        const auto& b=nodes[id];
        double u=0.,v=best;
        for(int j=0;j<3;j++){
            if(std::abs(d[j])<1.e-15){
                if(o[j]<b.low[j]-1.e-9||o[j]>b.high[j]+1.e-9)return;
            }else{
                double f=(b.low[j]-o[j])/d[j],g=(b.high[j]-o[j])/d[j];
                if(g<f)std::swap(f,g);
                u=std::max(u,f);v=std::min(v,g);
                if(v+1.e-9<u)return;
            }
        }
        if(b.first){query(b.first,o,d,hit,best);query(b.second,o,d,hit,best);return;}
        for(int e=b.start;e<b.stop;e++){
            auto &t=data[seq[e]];
            V m=t.b-t.a,n=t.c-t.a,h=d.cross(n);
            double det=m.dot(h);if(std::abs(det)<1.e-16)continue;
            V l=o-t.a;
            double w=l.dot(h)/det;if(w< -1.e-10||w>1.+1.e-10)continue;
            V a=l.cross(m);
            double z=d.dot(a)/det;
            if(z< -1.e-10||w+z>1.+1.e-10)continue;
            double q=n.dot(a)/det;
            if(q>=0.&&q<best){hit=seq[e];best=q;}
        }
    }
};
extern "C" OUT void hit(int n,const Tri*mesh,int rays,const Seg*input,int32_t*id,double*distance){
    Tree tri(n,mesh);
    for(int r=0;r<rays;r++){
        int code=-1;double travel=1.+1.e-10;
        tri.query(0,input[r].a,input[r].b-input[r].a,code,travel);
        id[r]=code;
        distance[r]=travel;
    }
}
