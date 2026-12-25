"""Altroz body as a solid shape, from published size (3990 x 1755 x 1523 mm, wheelbase 2501 mm). x runs back from the nose, y to the left, z up. Metres."""
import numpy as np
AX=(0.80,3.301); WR=0.312; ARCH=0.352
def crv(v,pts):
    p=np.array(pts,float); x,y=p[:,0],p[:,1]; d=np.gradient(y,x); i=np.clip(np.searchsorted(x,v)-1,0,len(x)-2); h=x[i+1]-x[i]; t=np.clip((v-x[i])/h,0,1)
    m=np.zeros_like(y); s=np.diff(y)/np.diff(x); m[0],m[-1]=s[0],s[-1]
    for k in range(1,len(x)-1): m[k]=0 if s[k-1]*s[k]<=0 else 2*s[k-1]*s[k]/(s[k-1]+s[k])
    return (2*t**3-3*t**2+1)*y[i]+(t**3-2*t**2+t)*h*m[i]+(-2*t**3+3*t**2)*y[i+1]+(t**3-t**2)*h*m[i+1]
def smax(a,b,k): h=np.maximum(k-np.abs(a-b),0)/k; return np.maximum(a,b)+h*h*k*.25
def smin(a,b,k): return -smax(-a,-b,k)
def tri(v,c,w): return np.maximum(0,1-np.abs(v-c)/w)
def gau(v,c,w): return np.exp(-((v-c)/w)**2)
# side view, centre line
TOP=[(0,.79),(.10,.835),(.24,.893),(.54,.980),(.86,1.028),(1.06,1.050),(1.4,1.03),(2.0,1.05),(2.8,1.12),(3.3,1.17),(3.7,1.17),(3.99,1.12)]
ROOF=[(1.2,1.16),(1.55,1.335),(1.72,1.420),(1.96,1.470),(2.2,1.493),(2.6,1.505),(2.8,1.502),(3.1,1.486),(3.35,1.461),(3.55,1.434),(3.9,1.37)]
NOSE=[(.15,.24),(.215,.15),(.262,.010),(.292,-.012),(.40,-.006),(.55,-.012),(.66,-.008),(.74,-.006),(.80,-.002),(.86,.05),(.92,.14)]
TAIL=[(.15,.22),(.27,.13),(.335,.05),(.40,.016),(.455,.0),(.485,.002),(.52,.020),(.62,.026),(.72,.024),(.795,.012),(.825,.010),(.850,.034),(.90,.052),(.98,.050),(1.035,.030),(1.055,.032),(1.13,.11),(1.2,.18)]
FPLAN=[(0,0),(.3,.010),(.5,.037),(.62,.072),(.72,.130),(.80,.232),(.86,.42),(.90,.72)]
RPLAN=[(0,0),(.4,.018),(.6,.055),(.72,.12),(.80,.22),(.86,.42),(.90,.7)]
WLOW=[(.15,.775),(.24,.815),(.34,.845),(.45,.848),(.58,.846),(.70,.858),(.80,.868),(.86,.866),(.93,.846),(1.0,.81),(1.08,.76)]
WGH=[(.9,.815),(.98,.795),(1.05,.772),(1.15,.734),(1.25,.692),(1.35,.645),(1.45,.59),(1.55,.52)]
C=dict(rt=.030,rz=0.,hx0=3.56,hx1=3.87,hb=.09,ws=0.,rf=0.,qa=.052,qb=.05,tf=.012,tz=.03,bow=.10,wx0=1.064,wz0=1.082,wx1=1.723,wz1=1.416,kn=.035)
def apply(d):
    g=globals(); [g.__setitem__(k,[tuple(p) for p in v]) for k,v in d['curves'].items()]; C.update(d['c'])
import os,json
_f=os.path.join(os.path.dirname(os.path.abspath(__file__)),'shape.json')
if os.path.exists(_f): apply(json.load(open(_f)))
def field(X,Y,Z):
    A=np.abs(Y); q=(A/.8)**2
    f_top=(Z+C['qa']*q+C['qb']*q**3-crv(X,TOP))*.95
    hood=np.clip((1.15-X)/.25,0,1)*np.clip((X-.12)/.2,0,1); yr=.40+.17*np.clip(X,0,1); f_top=f_top-.009*hood*gau(A,yr,.085)
    f_front=(crv(A,FPLAN)+crv(Z,NOSE)-X)*.88
    f_rear=(X-(3.99-crv(A,RPLAN)-crv(Z,TAIL)))*.88
    taper=1-C['tf']*np.clip((.75-X)/.75,0,1)**1.5-C['tz']*np.clip((1.0-X)/.6,0,1)*np.clip((Z-.62)/.2,0,1)-C['rt']*np.clip((X-3.0)/.99,0,1)**1.7-C['rz']*np.clip((X-3.0)/.8,0,1)**1.5*np.clip((Z-.60)/.35,0,1)
    lift=.135*np.clip((X-1.15)/2.1,0,1)*np.clip((Z-.55)/.35,0,1)
    side=crv(Z-lift,WLOW)*taper
    door=np.clip((X-1.02)/.25,0,1)*np.clip((3.0-X)/.3,0,1)
    zs=.3638+.0866*X; side=side-.024*door*gau(Z,zs+.17,.10)+.015*tri(Z-lift,.845,.055)*np.clip((X-.55)/.3,0,1)+.013*door*np.where(Z>zs,np.maximum(0,1-(Z-zs)/.030),np.exp(-((Z-zs)/.11)**2))
    for ax,s in zip(AX,(.029,.030)):
        r=np.hypot(X-ax,Z-WR); side=side+s*gau(r,ARCH+.012,.055)*np.clip((Z-.2)/.15,0,1)
    f_side=(A-side)*.97
    low=smax(smax(f_top,f_front,C['kn']),f_rear,.07); low=smax(low,f_side,.075); low=smax(low,.185-Z,.05)
    # cabin
    q2=(A/.65)**2
    w0,w1=np.array([C['wx0'],C['wz0']]),np.array([C['wx1'],C['wz1']]); d=(w1-w0)/np.hypot(*(w1-w0)); xs=X-C['bow']*q2
    f_ws=-((xs-w0[0])*d[1]-(Z-w0[1])*d[0]); f_ws=f_ws
    h0,h1=np.array([C['hx0'],1.355]),np.array([C['hx1'],1.133]); e=(h1-h0)/np.hypot(*(h1-h0)); xr=X+C['hb']*q2
    f_hg=-((xr-h0[0])*e[1]-(Z-h0[1])*e[0])
    f_roof=(Z+.030*q2+.022*q2**3-crv(X,ROOF)-C['rf'])*.97
    wg=(crv(Z,WGH)+C['ws'])*(1-.075*np.clip((X-2.5)/1.3,0,1)**1.6-.03*np.clip((1.9-X)/.9,0,1)); f_gs=(A-wg)*.94
    gh=smax(smax(f_ws,f_roof,.13),f_hg,.05); gh=smax(gh,f_gs,.075); gh=np.maximum(gh,.80-Z); gh=smax(gh,(X-(3.945-crv(A,RPLAN)))*.9,.03)
    # roof spoiler over the hatch glass
    sp=smax(np.maximum(np.abs(Z-(1.436-.17*(X-3.5)-.03*q2))-(.026-.09*np.clip(X-3.42,0,.2)),3.25-X),smax(X-(C['hx0']-.012-.05*q2),A-.500,.06),.02); gh=smin(gh,sp,.05)
    f=smin(low,gh,.030)
    for ax in AX: f=np.maximum(f,-np.maximum(np.hypot(X-ax,Z-WR)-ARCH,.52-A))
    return f
def ysurf(x,z):
    'Half width of the flank at a side-view point.'
    x,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(z,float)); lo,hi=np.zeros(x.shape),np.full(x.shape,1.)
    for _ in range(40): m=(lo+hi)/2; ins=field(x,m,z)<0; lo=np.where(ins,m,lo); hi=np.where(ins,hi,m)
    return lo
def mesh(h):
    import openvdb as vdb
    x=np.arange(-.06,4.06,h,dtype=np.float32); y=np.arange(-.96,.96+h,h,dtype=np.float32); z=np.arange(.12,1.60,h,dtype=np.float32)
    F=np.empty((len(x),len(y),len(z)),np.float32); Y,Z=np.meshgrid(y,z,indexing='ij')
    for i,v in enumerate(x): F[i]=field(np.full_like(Y,v),Y,Z)
    g=vdb.FloatGrid(background=1.0); g.copyFromArray(np.clip(F,-.2,.2)); g.transform=vdb.createLinearTransform(1.0); p,q=g.convertToQuads(isovalue=0.0)
    return p*h+np.array([x[0],y[0],z[0]]),q[:,::-1]
