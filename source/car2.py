import sys
from car import *
import openvdb as vdb
T2=json.load(open(R+'/traced2.json')); GREY=(.026,.031,.038)
MODE=next((m for m in ('day','dusk','night','rain') if m in sys.argv),'dawn'); BY=lambda **k: k.get(MODE,k['dawn']); WET='wet' in sys.argv # drizzle: the same hour under thin, low cloud, with wet rock
HOUR=next((h for h in ('dawn','day','dusk') if 'at_'+h in sys.argv),'') if MODE=='rain' else '' # heavy rain and storm, still showing the time of day
NAME=HOUR+'rain' if HOUR else MODE+('wet' if WET else '')
_M={}
CACHE=R+'/cache'; os.makedirs(CACHE,exist_ok=True)
def mask(n,blur=0):
    k=(n,blur)
    if k not in _M:
        im=bpy.data.images.load(f'{R}/masks/m_{n}.png',check_existing=True); W,H=im.size; a=np.empty(W*H*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(H,W,4)[...,0]
        if blur:
            g=np.exp(-.5*(np.arange(-3*blur,3*blur+1)/blur)**2); g/=g.sum()
            for ax in (0,1): a=np.apply_along_axis(lambda r: np.convolve(r,g,'same'),ax,a)
        _M[k]=a
    return _M[k]
def at(n,u,z,blur=0):
    a=mask(n,blur); H,W=a.shape; x=np.clip(u*1000-.5,0,W-1.01); y=np.clip(z*1000-.5,0,H-1.01); i=x.astype(int); j=y.astype(int); fx,fy=x-i,y-j; return (a[j,i]*(1-fx)+a[j,i+1]*fx)*(1-fy)+(a[j+1,i]*(1-fx)+a[j+1,i+1]*fx)*fy
def full(X,Y,Z):
    """Body with its recesses cut in."""
    f=body.field(X,Y,Z); A=np.abs(Y); d=np.zeros_like(f)
    fr=X<1.02; s=A+X
    if fr.any():
        S,Zf=s[fr],Z[fr]; g=.026*at('fgrille',S,Zf,3)+.055*at('flamp',S,Zf,3)+.046*at('ffog',S,Zf,3)+.055*at('fmouth',S,Zf,4)*(1-.72*np.clip(np.cos((Zf-.352)*2*np.pi/.043)*2.2-1.1,0,1))-.007*at('flip',S,Zf,3)-.013*at('fsurr',S,Zf,5)-.007*at('fshelf',S,Zf,9)+.005*at('fslit',S,Zf,5)+.010*at('fcorner',S,Zf,3); d[fr]+=g
    sd=(X>1.0)&(X<3.7)&(A>.4)
    if sd.any(): d[sd]+=.004*at('sblack',X[sd],Z[sd],2)+.024*at('shandle',X[sd],Z[sd],12)
    rr=X>3.42
    if rr.any(): S,Zr=A[rr]+3.99-X[rr],Z[rr]; d[rr]+=.004*at('rblack',S,Zr,3)+.008*at('rlamp',S,Zr,3)-.013*at('rguard',S,Zr,4)+.020*at('rplate',S,Zr,3)+.006*at('rdiff',S,Zr,3)
    return f+d
def fine(h,fn):
    import hashlib; k=hashlib.md5((open(R+'/body.py').read()+open(R+'/traced2.json').read()+open(__file__).read().split('def full')[1].split('def fine')[0]+fn.__name__+str(h)).encode()).hexdigest()[:12]; f=f'{CACHE}/{k}.npz'
    if os.path.exists(f): z=np.load(f); return z['p'],z['q'],z['n']
    r=_fine(h,fn); np.savez(f,p=r[0],q=r[1],n=r[2]); return r
def _fine(h,fn):
    x=np.arange(-.05,4.05,h,dtype=np.float32); y=np.arange(-.93,.93+h,h,dtype=np.float32); z=np.arange(.14,1.56,h,dtype=np.float32); F=np.empty((len(x),len(y),len(z)),np.float32); Y,Z=np.meshgrid(y,z,indexing='ij')
    # quick coarse pass first, then full detail only close to the surface
    H=.02; cx,cy,cz=[np.arange(a[0]-H,a[-1]+2*H,H) for a in (x,y,z)]; cY,cZ=np.meshgrid(cy,cz,indexing='ij'); C=np.stack([body.field(np.full(cY.shape,v),cY,cZ) for v in cx]); jy,jz=((y-cy[0])/H).round().astype(int),((z-cz[0])/H).round().astype(int)
    def sl(i):
        v=x[i]; c=C[int(round((v-cx[0])/H))][jy][:,jz]; m=np.abs(c)<.10; o=np.where(c<0,-.03,.03).astype(np.float32)
        if m.any(): o[m]=np.clip(fn(np.full(int(m.sum()),float(v)),Y[m].astype(float),Z[m].astype(float)),-.03,.03)
        F[i]=o
    for n_ in (('fgrille',3),('flamp',3),('ffog',3),('flip',3),('fsurr',5),('fshelf',9),('fslit',4),('fcorner',3),('fmouth',4),('sblack',2),('shandle',14),('rblack',3),('rlamp',3),('rplate',3),('rdiff',3),('rguard',4)): mask(*n_)
    from concurrent.futures import ThreadPoolExecutor as TP; pool=TP(7); list(pool.map(sl,range(len(x)))); fn1=fn; fn=lambda *p: np.concatenate(list(pool.map(lambda c: fn1(*c),zip(*[np.array_split(v,28) for v in p]))))
    g=vdb.FloatGrid(background=.03); g.copyFromArray(F); p,q=g.convertToQuads(isovalue=0.0); del F; p=p*h+np.array([x[0],y[0],z[0]])
    def grad(p,e=.0025):
        G=np.empty_like(p)
        for k in range(3): o=np.zeros(3); o[k]=e; a,b=p+o,p-o; G[:,k]=(fn(*a.T)-fn(*b.T))/(2*e)
        return G
    for _ in range(2): G=grad(p); f=fn(*p.T); n2=np.maximum((G**2).sum(1),.25); p=p-np.clip(f/n2,-h,h)[:,None]*G
    G=grad(p); return p,q,G/np.linalg.norm(G,axis=1)[:,None]
def surf(n,p,q,N):
    d=bpy.data.meshes.new(n); d.vertices.add(len(p)); d.vertices.foreach_set('co',p.astype(np.float32).ravel()); d.loops.add(q.size); d.loops.foreach_set('vertex_index',q.astype(np.int32).ravel()); d.polygons.add(len(q)); d.polygons.foreach_set('loop_start',np.arange(0,q.size,4,dtype=np.int32)); d.update(calc_edges=True); d.shade_smooth(); d.normals_split_custom_set_from_vertices(N.astype(np.float32)); o=bpy.data.objects.new(n,d); bpy.context.collection.objects.link(o)
    w=p[q.ravel()]; A=np.abs(w[:,1])
    for k,a,wd in (('f',A+w[:,0],2.2),('s',w[:,0],4.1),('r',A+3.99-w[:,0],1.8)): u=d.uv_layers.new(name=k); u.data.foreach_set('uv',np.c_[a/wd,w[:,2]/1.6].astype(np.float32).ravel())
    return o
class Sh:
    """Small helper for wiring materials."""
    def __init__(s,n): s.m=bpy.data.materials.new(n); s.m.use_nodes=True; s.t=s.m.node_tree; s.N,s.L=s.t.nodes,s.t.links; s.N.clear(); s.out=s.N.new('ShaderNodeOutputMaterial'); s.geo=s.N.new('ShaderNodeNewGeometry'); p=s.N.new('ShaderNodeSeparateXYZ'); s.obj=s.N.new('ShaderNodeTexCoord'); s.L.new(s.obj.outputs['Object'],p.inputs[0]); s.x,s.y,s.z=p.outputs; s.cur=None
    def M(s,op,a,b=None,c=None,clamp=True):
        k=s.N.new('ShaderNodeMath'); k.operation=op; k.use_clamp=clamp and op in('MULTIPLY','ADD','MAXIMUM')
        for i,v in enumerate((a,b,c)):
            if v is None: continue
            if isinstance(v,(int,float)): k.inputs[i].default_value=v
            else: s.L.new(v,k.inputs[i])
        return k.outputs[0]
    def img(s,n):
        k=s.N.new('ShaderNodeTexImage'); k.image=bpy.data.images.load(f'{R}/masks/m_{n}.png',check_existing=True); k.image.colorspace_settings.name='Non-Color'; k.extension='CLIP'; u=s.N.new('ShaderNodeUVMap'); u.uv_map=n[0]; s.L.new(u.outputs[0],k.inputs[0]); c=k.outputs[0]
        return s.M('MULTIPLY',c,s.M('LESS_THAN',s.x,1.02)) if n[0]=='f' else s.M('MULTIPLY',c,s.M('GREATER_THAN',s.x,3.35)) if n[0]=='r' else s.M('MULTIPLY',c,s.M('GREATER_THAN',s.M('ABSOLUTE',s.y),.42))
    def P(s,c,ro,me=0.,coat=0.,em=0.,ec=(1,1,1),nrm=None):
        b=s.N.new('ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=ro; b.inputs['Metallic'].default_value=me; b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=.015; b.inputs['Emission Color'].default_value=(*ec,1); b.inputs['Emission Strength'].default_value=em
        if nrm is not None: s.L.new(nrm,b.inputs['Normal'])
        return b.outputs[0]
    def pane(s,tint,ior=1.5,nrm=None):
        t=s.N.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(*tint,1); g=s.N.new('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value=.0; fr=s.N.new('ShaderNodeFresnel'); fr.inputs[0].default_value=ior
        if nrm is not None: s.L.new(nrm,g.inputs['Normal']); s.L.new(nrm,fr.inputs['Normal'])
        k=s.N.new('ShaderNodeMixShader'); s.L.new(fr.outputs[0],k.inputs[0]); s.L.new(t.outputs[0],k.inputs[1]); s.L.new(g.outputs[0],k.inputs[2]); return k.outputs[0]
    def over(s,sh,fac=None):
        if fac is None: s.cur=sh; return
        k=s.N.new('ShaderNodeMixShader'); s.L.new(fac,k.inputs[0]); s.L.new(s.cur,k.inputs[1]); s.L.new(sh,k.inputs[2]); s.cur=k.outputs[0]
    def done(s): s.L.new(s.cur,s.out.inputs[0]); return s.m
def skin(night):
    s=Sh('car'); M=s.M; A=M('ABSOLUTE',s.y); lin=lambda k,c: M('MULTIPLY_ADD',s.z,k,c)
    lay=s.N.new('ShaderNodeTexVoronoi'); lay.inputs['Scale'].default_value=1400; tc=s.N.new('ShaderNodeTexCoord'); s.L.new(tc.outputs['Object'],lay.inputs[0]); nm=s.N.new('ShaderNodeNormalMap'); nm.inputs[0].default_value=.10; s.L.new(lay.outputs['Color'],nm.inputs[1])
    b=s.N.new('ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value=(*GREY,1); b.inputs['Metallic'].default_value=.55; b.inputs['Roughness'].default_value=.38; b.inputs['Coat Weight'].default_value=1; b.inputs['Coat Roughness'].default_value=.012; b.inputs['Coat IOR'].default_value=1.5; s.L.new(nm.outputs[0],b.inputs['Normal']); s.L.new(s.geo.outputs['Normal'],b.inputs['Coat Normal']); s.over(b.outputs[0])
    gloss=s.P((.0035,.0035,.004),.13); satin=s.P((.010,.010,.011),.42); s.over(satin,M('LESS_THAN',s.z,.205)); s.over(gloss,M('MAXIMUM',s.img('fblack'),M('MAXIMUM',s.img('sblack'),s.img('rblack')))); s.over(satin,s.img('fmouth')); s.over(s.P((.016,.017,.019),.38),s.img('fcorner')); s.over(satin,s.img('rdiff')); s.over(s.P((.020,.021,.023),.5),s.img('rguard')); s.over(s.P((.50,.51,.53),.28,1.),s.img('rsilver')); s.over(s.P((.018,.019,.021),.12,.2,.8),s.img('fwing'))
    s.over(s.P((.0015,.0015,.002),.9),M('MAXIMUM',M('MAXIMUM',s.img('sgap'),s.img('rgap')),s.img('fgap')))
    gr=s.img('fgrille'); s.over(s.P((.0012,.0012,.0012),.9),gr); s.over(s.P((.010,.010,.011),.20,0,.3),M('MULTIPLY',gr,s.img('fhex')))
    s.over(s.P((.016,.017,.019),.22,.6),s.img('flamp')); s.over(s.P((.02,.02,.022),.25,.5),s.img('ffog')); ch=s.P((.72,.73,.75),.07,1.); s.over(ch,s.img('fchrome')); s.over(s.P((.42,.43,.45),.20,1.),s.img('schrome'))
    wv=s.N.new('ShaderNodeTexWave'); wv.bands_direction='DIAGONAL'; wv.inputs['Scale'].default_value=26; s.L.new(tc.outputs['Object'],wv.inputs['Vector']); bw=s.N.new('ShaderNodeBump'); bw.inputs['Distance'].default_value=.004; bw.inputs['Strength'].default_value=.55; s.L.new(wv.outputs['Fac'],bw.inputs['Height'])
    s.over(s.P((.010,.010,.011),.2),s.img('rlamp')); s.over(s.P((.25,.0025,.005),.13,.25,.6,BY(dawn=.10,night=3.6,dusk=1.6,rain=1.6),(1.,.015,.02),bw.outputs[0]),s.img('rred')); s.over(s.P((.36,.004,.007),.14,.2,.6,.02,(1.,.015,.02),bw.outputs[0]),s.img('rrefl')); s.over(s.P((.62,.63,.66),.14,.75,0,0,(1,1,1),bw.outputs[0]),s.img('rwhite'))
    # screens: black border, then glass
    bx=lambda z0,z1,k,c,xs: M('MULTIPLY',M('MULTIPLY',M('GREATER_THAN',s.z,z0),M('LESS_THAN',s.z,z1)),M('MULTIPLY',xs,M('LESS_THAN',A,lin(k,c))))
    c_=body.C; ws_m=(c_['wx1']-c_['wx0'])/(c_['wz1']-c_['wz0']); wsx=M('MULTIPLY',M('MULTIPLY',M('LESS_THAN',s.x,1.80),M('GREATER_THAN',s.x,.80)),M('MAXIMUM',M('GREATER_THAN',s.z,1.046),M('LESS_THAN',M('ABSOLUTE',M('SUBTRACT',s.x,M('MULTIPLY_ADD',s.z,ws_m,c_['wx0']-ws_m*c_['wz0']))),.040))); hx=M('GREATER_THAN',s.x,3.40); glass=s.pane((.62,.66,.65)); dark=s.pane((.40,.43,.44))
    # side windows reflect with one smooth curve; the body's own fine unevenness broke the reflection into grain
    v=s.N.new('ShaderNodeCombineXYZ'); s.L.new(M('MULTIPLY_ADD',s.x,.10,-.23),v.inputs[0]); s.L.new(M('SIGN',s.y),v.inputs[1]); s.L.new(M('MULTIPLY_ADD',s.z,.70,-.50),v.inputs[2])
    w=s.N.new('ShaderNodeVectorTransform'); w.vector_type='NORMAL'; w.convert_from='OBJECT'; w.convert_to='WORLD'; s.L.new(v.outputs[0],w.inputs[0]); u=s.N.new('ShaderNodeVectorMath'); u.operation='NORMALIZE'; s.L.new(w.outputs[0],u.inputs[0]); side=s.pane((.40,.43,.44),1.5,u.outputs[0])
    s.over(gloss,bx(.985,1.424,-.44,1.185,wsx)); s.over(s.P((.022,.023,.025),.62),bx(.985,1.043,-.44,1.185,wsx)); g1,g2,g3=bx(1.066,1.402,-.44,1.158,wsx),bx(1.128,1.366,-.46,1.120,hx),s.img('sglass'); s.over(glass,g1); s.over(gloss,bx(1.10,1.40,-.42,1.142,hx)); s.over(dark,g2); s.over(side,g3)
    ins=M('MULTIPLY',s.geo.outputs['Backfacing'],M('SUBTRACT',1.,M('MAXIMUM',g1,M('MAXIMUM',g2,g3)))); s.over(s.P((.012,.012,.013),.8),ins); s.over(s.P((.33,.29,.235),.85),M('MULTIPLY',ins,M('GREATER_THAN',s.z,1.10))); return s.done()
def glassmask():
    """White where there is glass, black elsewhere, for blending new windows into finished pictures."""
    s=Sh('gm'); M=s.M; A=M('ABSOLUTE',s.y); lin=lambda k,c: M('MULTIPLY_ADD',s.z,k,c); bx=lambda z0,z1,k,c,xs: M('MULTIPLY',M('MULTIPLY',M('GREATER_THAN',s.z,z0),M('LESS_THAN',s.z,z1)),M('MULTIPLY',xs,M('LESS_THAN',A,lin(k,c)))); c_=body.C; ws_m=(c_['wx1']-c_['wx0'])/(c_['wz1']-c_['wz0']); wsx=M('MULTIPLY',M('MULTIPLY',M('LESS_THAN',s.x,1.80),M('GREATER_THAN',s.x,.80)),M('MAXIMUM',M('GREATER_THAN',s.z,1.046),M('LESS_THAN',M('ABSOLUTE',M('SUBTRACT',s.x,M('MULTIPLY_ADD',s.z,ws_m,c_['wx0']-ws_m*c_['wz0']))),.040))); v=M('MAXIMUM',bx(1.066,1.402,-.44,1.158,wsx),M('MAXIMUM',bx(1.128,1.366,-.46,1.120,M('GREATER_THAN',s.x,3.40)),s.img('sglass'))); e=s.N.new('ShaderNodeEmission'); s.L.new(v,e.inputs[0]); s.over(e.outputs[0]); return s.done()
def shell2(night=False,h=None):
    h=h or (.0065 if DRAFT else .0038); o=surf('body',*fine(h,full)); o.data.materials.append(skin(night))
    # clear lamp covers follow the uncut body
    p,q,N=fine(.011,body.field); c=p[q].mean(1); s_=np.abs(c[:,1])+c[:,0]; keep=((c[:,0]<1.02)&(np.maximum(at('flamp',s_,c[:,2],8),at('ffog',s_,c[:,2],8))>.02))|((c[:,0]>3.36)&(at('rlamp',np.abs(c[:,1])+3.99-c[:,0],c[:,2],8)>.02)); q=q[keep]; ids,inv=np.unique(q,return_inverse=True); lens=surf('lens',p[ids],inv.reshape(-1,4),N[ids]); s=Sh('lens'); clear=s.N.new('ShaderNodeBsdfTransparent').outputs[0]; s.over(clear); cv=s.pane((.97,.98,.99),1.36); s.over(cv,s.img('flamp')); s.over(cv,s.img('ffog')); s.over(cv,s.img('rlamp')); lens.data.materials.append(s.done())
def rbox(loc,size,m,r=.03,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.scale=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); b=o.modifiers.new('b','BEVEL'); b.width=min(r,min(size)*.49); b.segments=5; o.data.materials.append(m); [setattr(p,'use_smooth',True) for p in o.data.polygons]; return o
def cabin():
    lea=mat('leather',(.020,.0155,.0125),.36); pl=mat('plastic',(.018,.018,.020),.55); si=mat('satin',(.3,.3,.32),.3,.9)
    rbox((2.3,0,.42),(2.6,1.35,.06),pl); rbox((1.42,0,.86),(.42,1.36,.24),pl,.09); rbox((1.60,0,.80),(.12,.34,.30),pl,.05); rbox((3.32,0,.86),(.5,1.2,.05),pl,.02)
    scr=mat('screen',(.01,.012,.02),.1,0,1.,((.25,.45,.9),.02)); rbox((1.605,0,1.005),(.02,.25,.15),scr,.01,(0,-.18,0))
    for y in (-.36,.36):
        rbox((2.05,y,.60),(.50,.48,.16),lea,.07,(0,.08,0)); rbox((2.33,y,.90),(.15,.48,.62),lea,.07,(0,.24,0)); rbox((2.435,y,1.262),(.09,.27,.17),lea,.045,(0,.2,0))
        for k in (-.19,.19): rbox((2.29,y+k,.88),(.16,.10,.46),lea,.045,(0,.24,0))
    rbox((3.00,0,.60),(.46,1.2,.16),lea,.07); rbox((3.22,0,.88),(.15,1.2,.52),lea,.07,(0,.3,0)); [rbox((3.33,y,1.17),(.08,.24,.13),lea,.04,(0,.3,0)) for y in (-.38,.38)]
    bpy.ops.mesh.primitive_torus_add(major_radius=.18,minor_radius=.016,location=(1.70,.36,.985),rotation=(0,-1.13,0),major_segments=48); bpy.context.object.data.materials.append(lea); rbox((1.695,.36,.98),(.05,.12,.10),pl,.03,(0,-1.13+math.pi/2,0)); rbox((1.70,.36,.985),(.02,.34,.03),si,.01,(0,.44,0))
    rbox((1.80,0,1.385),(.03,.22,.055),pl,.02)
    crm=mat('cream',(.34,.295,.235),.75); blk=mat('belt',(.012,.012,.013),.7)
    for sg in (-1,1): # cream pillars and door panels, black belts
        y=float(body.ysurf(np.array([2.315]),np.array([1.36]))[0]); rbox((2.315,sg*(y-.060),1.16),(.10,.035,.36),crm,.015,(0,-.10,0)); rbox((2.315,sg*(y-.090),1.10),(.045,.008,.50),blk,.003,(0,-.16,0))
        for x0,x1 in ((1.45,2.36),(2.55,3.10)): y=float(body.ysurf(np.array([(x0+x1)/2]),np.array([.86]))[0]); rbox(((x0+x1)/2,sg*(y-.10),.80),(x1-x0,.03,.20),crm,.08)
    curtains()
def curtains():
    """The owner's black window curtains: pleated cloth on a rail above and below, drawn back to the rear edge of each side window."""
    a=mask('sglass'); H,W=a.shape; on=a>.5; cols=np.nonzero(on.any(0))[0]; cut=np.nonzero(np.diff(cols)>1)[0]; runs=[(r[0],r[-1]) for r in np.split(cols,cut+1)]; runs=sorted(sorted(runs,key=lambda r:r[0]-r[1])[:2]); print('WINDOWS',runs)
    m=bpy.data.materials.new('curtain'); m.use_nodes=True; N=m.node_tree; b=N.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.020,.020,.023,1); b.inputs['Roughness'].default_value=.50; b.inputs['Sheen Weight'].default_value=.9; b.inputs['Sheen Roughness'].default_value=.45
    t=N.nodes.new('ShaderNodeBsdfTranslucent'); t.inputs[0].default_value=(.05,.05,.055,1); x=N.nodes.new('ShaderNodeMixShader'); x.inputs[0].default_value=.18; N.links.new(b.outputs[0],x.inputs[1]); N.links.new(t.outputs[0],x.inputs[2]); N.links.new(x.outputs[0],N.nodes['Material Output'].inputs[0])
    for w,(c0,c1) in enumerate(runs):
        L=(c1-c0)/1000; cover,folds=((.17,5),(.60,11))[w]; nu,nv=folds*22,40; u,v=np.meshgrid(np.linspace(0,1,nu),np.linspace(0,1,nv),indexing='ij') # u: 0 at the rear edge, 1 at the loose edge; v: 0 bottom, 1 top
        reach=cover*(1+.16*(1-v)*u)*(1-.05*np.sin(v*math.pi)*u); xs=(c1+6)/1000-L*reach*(u**1.12)
        ci=np.clip((xs*1000).astype(int),c0+3,c1-3); lo=np.array([np.nonzero(on[:,c])[0][0] for c in range(W) if c0+3<=c<=c1-3]); hi=np.array([np.nonzero(on[:,c])[0][-1] for c in range(W) if c0+3<=c<=c1-3]); k=lambda z: np.convolve(np.pad(z,20,'edge'),np.ones(41)/41,'valid'); z0,z1=k(lo.astype(float))/1000-.022,k(hi.astype(float))/1000+.014; zz=z0[ci-c0-3]*(1-v)+z1[ci-c0-3]*v
        ph=u*folds*2*math.pi+.55*np.sin(v*3.1+u*5)+.25*np.sin(u*17); tight=1-.45*np.exp(-((v-.03)/.05)**2)-.45*np.exp(-((v-.97)/.05)**2); fold=np.sin(ph)+.28*np.sin(2*ph+1.3); amp=(.0165 if w else .017)*tight*(.8+.3*np.sin(u*9+1)); ys=body.ysurf(xs.ravel(),np.clip(zz,.9,1.42).ravel()).reshape(xs.shape)-.034-amp*fold; xs=xs+.35*amp*np.cos(ph)
        idx=np.arange(nu*nv).reshape(nu,nv); f=[(int(idx[i,j]),int(idx[i+1,j]),int(idx[i+1,j+1]),int(idx[i,j+1])) for i in range(nu-1) for j in range(nv-1)]
        for sg in (-1,1):
            d=bpy.data.meshes.new('curtain'); d.from_pydata(np.stack([xs,sg*ys,zz],-1).reshape(-1,3).tolist(),[],f); d.materials.append(m); d.shade_smooth(); o=bpy.data.objects.new('curtain',d); bpy.context.collection.objects.link(o)
def inward(p,d): # along the surface normal
    p=np.array(p,float); e=.004; g=np.array([(body.field(*(p+e*np.eye(3)[k]))-body.field(*(p-e*np.eye(3)[k])))/(2*e) for k in range(3)]); g/=np.linalg.norm(g); return p-g*d,g
def lp(a,z,d=0.):
    """Points on the nose from (distance round the corner, height), pushed d inwards."""
    a,z,d=[np.asarray(v,float) for v in np.broadcast_arrays(a,z,d)]; lo,hi=np.zeros(a.shape),np.full(a.shape,.92)
    for _ in range(36): y=(lo+hi)/2; ins=body.field(a-y,y,z)<0; lo,hi=np.where(ins,y,lo),np.where(ins,hi,y)
    p=np.stack([a-lo,lo,z],-1); e=.006; g=np.stack([body.field(*np.moveaxis(p+e*np.eye(3)[k],-1,0))-body.field(*np.moveaxis(p-e*np.eye(3)[k],-1,0)) for k in range(3)],-1); g/=np.linalg.norm(g,axis=-1,keepdims=True); return p-g*d[...,None],g
_st=np.array(sorted(T2['stripe']+[T2['hoodedge'][0]])); _ch=np.array(sorted(T2['chrome']))
def K(px,py):
    """Place in the headlight picture (pixels) to place on the car."""
    px,py=np.asarray(px,float),np.asarray(py,float); a=.544+(px-195)/1478; v=np.clip((458-py)/160,0,1); t,b=np.interp(a,_st[:,0],_st[:,1])-.006,np.interp(a,_ch[:,0],_ch[:,1])+.010; return a,b+v*(t-b)
def line(P,n):
    P=np.array(P,float); L=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; t=np.linspace(0,L[-1],n); return np.c_[np.interp(t,L,P[:,0]),np.interp(t,L,P[:,1])]
def lamps(night):
    from mathutils import Vector; ch=mat('bezel',(.46,.47,.49),.09,1.); rb=mat('ribbed',(.30,.305,.32),.18,1.); dk=mat('lampdark',(.012,.012,.014),.18,.2); am=mat('amber',(.9,.22,.01),.15,0,1.,((1.,.3,.02),.05)); s=Sh('ball'); g=s.N.new('ShaderNodeBsdfGlass'); g.inputs['Roughness'].default_value=0; g.inputs['IOR'].default_value=1.46; s.over(g.outputs[0]); ball=s.done()
    on=mat('beam',(.9,.93,1.),.2,0,0,((.86,.92,1.),BY(dawn=1.2,night=60.,day=.10,dusk=16.,rain=14.))); led=mat('led',(.9,.93,1.),.25,0,0,((.86,.92,1.),BY(dawn=2.6,night=11.,day=1.6,dusk=5.,rain=5.)))
    def both(n,V,F,m,smooth=True):
        V=np.array(V,float); obj(n,V.tolist(),F,m,None,smooth); W=V*np.array([1,-1,1]); obj(n,W.tolist(),[tuple(reversed(f)) for f in F],m,None,smooth)
    def patch(L,Rr,d0,d1,ribs,m,amp=.0022,conv=K,nu=26,nv=121):
        L,Rr=line(L,nv),line(Rr,nv); t=np.linspace(0,1,nu)[:,None]; X=L[None,:,0]*(1-t)+Rr[None,:,0]*t; Y=L[None,:,1]*(1-t)+Rr[None,:,1]*t; a,z=conv(X,Y); d=d0+(d1-d0)*np.sin(t*np.pi)+amp*np.sin(np.linspace(0,1,nv)*2*np.pi*ribs)[None]; P,_=lp(a,z,d+0*X); i=np.arange(nu*nv).reshape(nu,nv); both('patch',P.reshape(-1,3),[tuple(q) for q in np.stack([i[:-1,:-1],i[1:,:-1],i[1:,1:],i[:-1,1:]],-1).reshape(-1,4).tolist()],m)
    def ribbon(P,wd,d,m,conv=K,n=40,th=.006):
        """A raised strip along a line; wd gives its half width at each corner, in picture units."""
        wd=np.array(wd,float); P=np.array(P,float); L=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; q=line(P,n); w=np.interp(np.linspace(0,L[-1],n),L,wd); e=np.gradient(q,axis=0); e/=np.linalg.norm(e,axis=1)[:,None]; o=np.c_[-e[:,1],e[:,0]]*w[:,None]; V=[]
        for k,dd in ((-1,th),(-.75,0),(.75,0),(1,th)): a,z=conv(*(q+o*k).T); V.append(lp(a,z,d+dd)[0])
        both('strip',np.concatenate(V),[(i+j*n,i+1+j*n,i+1+(j+1)*n,i+(j+1)*n) for j in range(3) for i in range(n-1)],m)
    def ring(c,g,r,m,t=.005):
        for sg in (1,-1):
            k=np.array([1,sg,1]); bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=t,major_segments=64,minor_segments=14,location=c*k,rotation=Vector(g*k).to_track_quat('Z','Y').to_euler()); o=bpy.context.object; o.data.materials.append(m); [setattr(p,'use_smooth',True) for p in o.data.polygons]
    def disc(c,g,r,m,h=.004):
        for sg in (1,-1): k=np.array([1,sg,1]); bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=h,location=c*k,rotation=Vector(g*k).to_track_quat('Z','Y').to_euler(),vertices=64); o=bpy.context.object; o.data.materials.append(m); [setattr(p,'use_smooth',True) for p in o.data.polygons if len(p.vertices)==4]
    def globe(c,r,m,g=None):
        for sg in (1,-1):
            k=np.array([1,sg,1]); bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=28,radius=r,location=c*k); o=bpy.context.object; o.data.materials.append(m); [setattr(p,'use_smooth',True) for p in o.data.polygons]
            if g is not None: o.scale=(1,1,.55); o.rotation_euler=Vector(g*k).to_track_quat('Z','Y').to_euler()
    aim=lambda g,f=.5: (lambda v: v/np.linalg.norm(v))(g*f+np.array([-.85,.22,0]))
    # projector: glass lens in a bright ring, with a dark barrel behind it
    a,z=K(862,376); c,g=lp(a,z,.036); g=aim(g); disc(c-g*.036,g,.043,dk,.03); ring(c+g*.004,g,.0385,ch,.0042); ring(c+g*.0005,g,.0445,dk,.004); globe(c+g*.002,.0345,ball,g); disc(c-g*.0155,g,.020,on,.002)
    # the bright arrow, its thin lower edge and the bracket beside the lens
    ribbon([(738,322),(660,355),(618,383)],[2.5,4,9],.016,ch); ribbon([(616,381),(645,420),(700,443),(745,449)],[10,13,9,2.5],.016,ch); ribbon([(745,449),(880,447),(980,425),(1030,385)],[2.2,2.2,2.2,1.5],.020,ch); ribbon([(738,322),(900,310),(1000,318)],[2,2,1.5],.024,ch)
    ribbon([(912,334),(966,330),(962,356),(935,384),(950,406)],[5,6,6,5,3],.026,ch)
    patch([(745,345),(748,372),(752,402)],[(792,345),(784,372),(792,402)],.034,.036,9,dk,.0016)
    # turn signal: ribbed bowl with an amber bulb
    patch([(382,316),(408,345),(424,382),(418,415),(404,442)],[(474,316),(478,345),(480,378),(476,412),(466,440)],.018,.034,15,rb); patch([(474,316),(480,378),(466,440)],[(588,330),(566,384),(530,440)],.030,.050,0,rb,0.)
    a,z=K(506,372); c,g=lp(a,z,.030); globe(c,.0085,am); ribbon([(382,314),(480,312),(590,326)],[2,2,2],.014,ch)
    # inner reflector and its rows of small dots
    patch([(150,306),(186,356),(222,400),(250,440)],[(206,306),(250,345),(276,395),(278,436)],.018,.032,13,rb); ribbon([(150,304),(206,304),(252,345),(278,396),(279,438)],[1.6]*5,.013,ch)
    V=[];F=[]
    for r in range(3):
        for x,y in line([(80+r*17,298),(204+r*17,449)],22):
            a,z=K(x,y); c,g=lp(a,z,.010); b=len(V); t1=np.cross(g,[0,0,1.]); t1/=np.linalg.norm(t1); t2=np.cross(g,t1); V+=[c+t1*.0026,c+t2*.0026,c-t1*.0026,c-t2*.0026,c+g*.0024]; F+=[(b,b+1,b+4),(b+1,b+2,b+4),(b+2,b+3,b+4),(b+3,b,b+4)]
    both('dots',V,F,rb,False)
    # fog lamp and the running light curved under it
    I=lambda a,z: (np.asarray(a,float),np.asarray(z,float)); patch(T2['drlout'],T2['drlin'],.013,.016,0,led,0.,I,10,90)
    hn=Sh('honey'); vo=hn.N.new('ShaderNodeTexVoronoi'); vo.feature='F1'; vo.inputs['Scale'].default_value=95; vo.inputs['Randomness'].default_value=.12; hn.L.new(hn.obj.outputs['Object'],vo.inputs['Vector']); bh=hn.N.new('ShaderNodeBump'); bh.inputs['Distance'].default_value=.006; bh.inputs['Strength'].default_value=.9; bh.invert=True; hn.L.new(vo.outputs['Distance'],bh.inputs['Height']); hn.over(hn.P((.80,.81,.84),.10,1.,0,2.2 if night else .10,(.86,.92,1.),bh.outputs[0])); patch(T2['fogtop'],T2['fogbot'],.022,.036,0,hn.done(),0.,I,26,90)
def mirrors():
    bl=mat('mirror',(.0035,.0035,.004),.07); gl=mat('mglass',(.8,.8,.82),.02,1.)
    for s in (-1,1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=80,ring_count=48,radius=1); o=bpy.context.object; n=np.array([v.co[:] for v in o.data.vertices]); e=lambda a,p: np.sign(a)*np.abs(a)**p; n=np.c_[e(n[:,0],.66),e(n[:,1],.55),e(n[:,2],.55)]
        n[:,0]=np.where(n[:,0]>.5,.5+(n[:,0]-.5)*.08,n[:,0]); t=np.clip((n[:,1]+1)/2,0,1); n[:,2]=np.where(n[:,2]<0,n[:,2]*(1-.52*t**1.2),n[:,2]*(1-.10*t)); n[:,1]=n[:,1]+.10*n[:,2]; n[:,0]=n[:,0]*(1-.16*np.clip(-n[:,2],0,1))+.34*t**2
        n=n*np.array([.100,.112,.082]); n[:,1]*=s; o.data.vertices.foreach_set('co',n.astype(np.float32).ravel()); o.data.update(); o.location=(1.400,s*.940,1.068); o.rotation_euler=(0,0,s*.10); o.data.materials.append(bl); [setattr(p,'use_smooth',True) for p in o.data.polygons]
        if s<0: bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
        rbox((1.385,s*.850,.985),(.070,.15,.026),bl,.012,(s*.22,0,0)); rbox((1.462,s*.950,1.074),(.006,.170,.112),gl,.003,(0,0,s*.10))
def wheel2(x,s,ms):
    tyre,rim,dark,face,steel=ms; e=bpy.data.objects.new('wheel',None); bpy.context.collection.objects.link(e); w=body.WR
    lathe('tyre',[(.206,-.082),(.222,-.094),(.250,-.099),(.280,-.097),(.300,-.086),(w-.004,-.068),(w-.0005,-.040),(w,0),(w-.0005,.040),(w-.004,.068),(.300,.086),(.292,.0905),(.289,.0895),(.280,.097),(.250,.099),(.232,.0965),(.229,.0945),(.222,.094),(.206,.082)],tyre,128,e)
    for r in (-.043,-.014,.014,.043): lathe('groove',[(w+.0006,r-.0045),(w+.0006,r+.0045)],dark,128,e)
    lathe('rim',[(.206,.084),(.213,.091),(.2175,.089),(.216,.083),(.209,.079),(.200,.070),(.193,.03),(.188,-.08)],rim,128,e); lathe('back',[(.19,-.03),(0,-.03)],dark,48,e); lathe('disc',[(.140,-.002),(.138,.004),(.060,.004)],steel,64,e); rbox((.115*math.cos(2.4),.012,.115*math.sin(2.4)),(.05,.05,.11),dark,.015,(0,-2.4,0)).parent=e
    lathe('hub',[(.070,.02),(.066,.050),(.052,.060),(.036,.0625)],rim,64,e); lathe('cap',[(.036,.0625),(.034,.068),(.028,.0705),(0,.072)],rim,48,e); lathe('capring',[(.026,.0712),(.0245,.0722),(.023,.0712)],face,48,e)
    for i in range(5):
        a=2*math.pi*(i+.5)/5+math.pi/2; bpy.ops.mesh.primitive_cylinder_add(radius=.0085,depth=.02,location=(.050*math.cos(a),.056,.050*math.sin(a)),rotation=(math.pi/2,0,0),vertices=6); bpy.context.object.data.materials.append(steel); bpy.context.object.parent=e
        for k in (-1,1):
            c=2*math.pi*i/5+math.pi/2; P=[]
            for r,off,wd,y in ((.040,.34,.0125,.0600),(.080,.235,.0135,.0655),(.130,.205,.0150,.0735),(.175,.215,.0185,.0800),(.207,.235,.0235,.0845)):
                q=c+k*off; ux,uz=math.cos(q),math.sin(q); nx,nz=-uz,ux; P.append([(r*ux-nx*wd,y,r*uz-nz*wd),(r*ux+nx*wd,y,r*uz+nz*wd),(r*ux+nx*(wd+.007),y-.012,r*uz+nz*(wd+.007)),(r*ux+nx*(wd+.004),y-.055,r*uz+nz*(wd+.004)),(r*ux-nx*(wd+.004),y-.055,r*uz-nz*(wd+.004)),(r*ux-nx*(wd+.007),y-.012,r*uz-nz*(wd+.007))])
            v=[p for g in P for p in g]; n=len(P)-1; obj('face',v,[(6*j,6*j+1,6*j+7,6*j+6) for j in range(n)],face,e,False); obj('side',v,[(6*j+a_,6*j+(a_+1)%6,6*j+6+(a_+1)%6,6*j+6+a_) for j in range(n) for a_ in (1,2,3,4,5)],rim,e,False)
    e.location=(x,s*.762,w); e.rotation_euler=(0,.31*x,0 if s>0 else math.pi)
def steel(x,s,ms):
    """The owner's wheel: a plain silver steel rim with sixteen round holes."""
    tyre,rim,dark,face,bolt=ms; e=bpy.data.objects.new('wheel',None); bpy.context.collection.objects.link(e); w=body.WR
    lathe('tyre',[(.196,-.080),(.206,-.092),(.232,-.099),(.262,-.099),(.288,-.090),(w-.006,-.070),(w-.0008,-.044),(w,0),(w-.0008,.044),(w-.006,.070),(.288,.090),(.2815,.0935),(.2790,.0922),(.262,.099),(.246,.1005),(.2445,.0990),(.2425,.1003),(.232,.099),(.214,.0955),(.206,.092),(.196,.080)],tyre,160,e)
    for r in (-.047,-.017,.017,.047): lathe('groove',[(w+.0006,r-.0040),(w+.0006,r+.0040)],dark,160,e)
    si=mat('steelrim',(.40,.41,.42),.36,.75,.25)
    lathe('rim',[(.1935,.076),(.1975,.0865),(.2020,.0895),(.2040,.0880),(.2035,.0835),(.1985,.0790),(.1955,.0715),(.1900,.0690),(.1845,.0660),(.1800,.0560),(.1765,.0440),(.1735,.0405),(.1690,.0400),(.1600,.0420),(.1400,.0465),(.1240,.0510),(.1165,.0565),(.1090,.0625),(.1010,.0650),(.0935,.0635),(.0870,.0570),(.0810,.0465),(.0750,.0410),(.0690,.0395),(.0420,.0395),(.0400,.036)],si,160,e)
    lathe('barrel',[(.176,.044),(.180,-.02),(.186,-.08)],dark,96,e); lathe('back',[(.17,.004),(0,.004)],dark,48,e)
    for i in range(16):
        a=2*math.pi*(i+.5)/16; c=(.1410*math.cos(a),0,.1410*math.sin(a)); bpy.ops.mesh.primitive_cylinder_add(radius=.0142,depth=.006,location=(c[0],.0444,c[2]),rotation=(math.pi/2,0,0),vertices=40); o=bpy.context.object; o.data.materials.append(dark); o.parent=e
        bpy.ops.mesh.primitive_torus_add(major_radius=.0148,minor_radius=.0016,major_segments=40,minor_segments=8,location=(c[0],.0468,c[2]),rotation=(math.pi/2,0,0)); o=bpy.context.object; o.data.materials.append(si); o.parent=e; [setattr(p,'use_smooth',True) for p in o.data.polygons]
    cap=mat('cap',(.010,.010,.011),.5); lathe('cap',[(.041,.036),(.0405,.052),(.037,.060),(.030,.0625),(.026,.0605),(.014,.061),(0,.0625)],cap,64,e); rust=mat('nut',(.10,.075,.06),.55,.6)
    for i in range(4):
        a=math.pi/4+i*math.pi/2; bpy.ops.mesh.primitive_cylinder_add(radius=.0098,depth=.022,location=(.0545*math.cos(a),.047,.0545*math.sin(a)),rotation=(math.pi/2,0,0),vertices=6); bpy.context.object.data.materials.append(rust); bpy.context.object.parent=e
        a+=math.pi/4; bpy.ops.mesh.primitive_cylinder_add(radius=.0052,depth=.004,location=(.066*math.cos(a),.0395,.066*math.sin(a)),rotation=(math.pi/2,0,0),vertices=24); bpy.context.object.data.materials.append(dark); bpy.context.object.parent=e
    e.location=(x,s*.760,w); e.rotation_euler=(0,.31*x,0 if s>0 else math.pi)
def well(x,s,m):
    a=np.linspace(-.42,math.pi+.42,40); v=[(x+.351*math.cos(t),s*y,body.WR+.351*math.sin(t)) for y in (.50,.79) for t in a]; n=len(a); obj('well',v,[(i,i+1,n+i+1,n+i) for i in range(n-1)],m)
def badge(x,z,r,ch,tilt=0):
    """The maker's ring and T, drawn simply."""
    s=1 if r>0 else -1; bk=mat('badgeback',(.003,.003,.004),.2,0,.5); bpy.ops.mesh.primitive_cylinder_add(radius=.050,depth=.006,location=(x-s*.003,0,z),rotation=(0,math.pi/2,0),vertices=64); o=bpy.context.object; o.scale=(.92,1.25,1); o.data.materials.append(bk)
    bpy.ops.mesh.primitive_torus_add(major_radius=.050,minor_radius=.0050,major_segments=64,minor_segments=12,location=(x,0,z),rotation=(math.pi/2,0,r)); o=bpy.context.object; o.scale=(1.25,.92,1); o.data.materials.append(ch); [setattr(p,'use_smooth',True) for p in o.data.polygons]
    for sg in (-1,1):
        q=[(.0035,-.0405),(.0290,-.0395),(.0225,-.022),(.0185,-.004),(.0200,.0015),(.034,.0035),(.0585,.0025),(.0570,.0125),(.034,.0165),(.0035,.0150)]; v=[(x+s*d,sg*a,z+b) for d in (0,.005) for a,b in q]; n=len(q); obj('t',v,[tuple(range(n,2*n)),tuple(range(n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],ch,None,False)
def fx(y,z,fn=None):
    'Front surface: how far back the car starts at a point seen from the front.'
    X=np.arange(-.08,2.2,.001); f=body.field(X,0*X+y,0*X+z); return float(X[(f<0).argmax()])
def parts2(night=False):
    ms=(mat('tyre',(.010,.010,.011),.62),mat('rim',(.022,.023,.026),.22,.7,.6),mat('dark',(.003,.003,.004),.6),mat('face',(.70,.71,.73),.16,1.),mat('steel',(.32,.32,.34),.32,1.)); ch=mat('chrome',(.75,.76,.78),.06,1.); bl=mat('gloss',(.004,.004,.005),.1,0,.8); gy=mat('trim',GREY,.34,.82,1.); sat=mat('sat',(.010,.010,.011),.45)
    for x in body.AX:
        for s in (-1,1): steel(x,s,ms); well(x,s,ms[2])
        obj('wall',[(x-.37,-.5,.18),(x+.37,-.5,.18),(x+.37,-.5,.72),(x-.37,-.5,.72),(x-.37,.5,.18),(x+.37,.5,.18),(x+.37,.5,.72),(x-.37,.5,.72)],[(0,1,2,3),(4,5,6,7)],ms[2])
    mirrors(); cabin(); lamps(night); hx,hy,hz=2.094,None,.890
    for s in (-1,1):
        for hx in (2.094,): hy=float(body.ysurf(hx,hz)); hm=mat('handle',(.20,.21,.23),.12,1.,.5); rbox((hx,s*(hy+.012),hz+.006),(.205,.018,.024),hm,.009,(0,-.09,0)); rbox((hx+.085,s*(hy+.012),hz+.014),(.045,.024,.036),hm,.014,(0,-.09,0))
        ry=float(body.ysurf(1.09,.80)); rbox((1.085,s*(ry+.003),.80),(.022,.012,.105),mat('rep',(.75,.75,.72),.12,0,1.),.006,(0,-.12,0))
        for y0,y1 in ((.62,.10),(.05,-.45)):
            if s>0: a,b=np.array([fx(y0,1.062)-.012,y0,1.068]),np.array([fx(y1,1.045)-.012,y1,1.050]); c=(a+b)/2; d=b-a; rbox(tuple(c),(.012,float(np.linalg.norm(d)),.012),sat,.004,(0,0,math.atan2(-d[0],d[1])))
    tx=mat('platetext',(.012,.012,.013),.4); pl=mat('plate',(.80,.80,.80),.32,0,.3); fr=mat('frame',(.012,.012,.013),.4)
    for x,z,r,s in ((min(fx(y,z) for y in (0,.25) for z in (.48,.535,.59))-.006,.535,-math.pi/2,-1),(3.985,.570,math.pi/2,1)):
        rbox((x-s*.004,0,z),(.008,.515,.130),fr,.004); rbox((x,0,z),(.006,.500,.115),pl,.003); text('ALTROZ',tx,(x+s*.0036,0,z),(math.pi/2,0,r),.090,.0006)
    badge(min(fx(0,z) for z in (.67,.712,.755))-.006,.712,-math.pi/2,ch); rx=lambda z: (lambda X: float(X[(full(X,0*X,0*X+z)<0).nonzero()[0].max()]))(np.arange(3.7,4.01,.0005)); badge(max(rx(z) for z in (.955,.975,.998,1.02,1.04))+.004,.998,math.pi/2,ch); c3=json.load(open(R+'/c3.json'))
    for i,l in enumerate('ALTROZ'): # wide letters, set well apart
        y=.2125*(2*i/5-1); o=text(l,ch,(max(rx(z) for z in (.905,.92,.935))+.003-.05*abs(y)**2,y,.920),(math.pi/2,0,math.pi/2),.030,.002); o.scale=(1.55,1,1); o.data.offset=.0006
    bz=c3['badge'][2]
    for y,r_ in ((-.392,.0095),(.392,.0095),(0,.0085)): # parking sensors and the camera
        z=.648 if y else .657; X_=np.arange(3.6,4.03,.0005); X_=float(X_[(body.field(X_,0*X_+y,0*X_+z)<0).nonzero()[0].max()]); bpy.ops.mesh.primitive_torus_add(major_radius=r_,minor_radius=.0016,location=(X_+.001,y,z),rotation=(0,math.pi/2,0)); bpy.context.object.data.materials.append(ch if y==0 else mat('sens',(.12,.125,.13),.35,.5))
    # gloss black wings either side of the spoiler
    U,L_=np.array(c3['wu']).reshape(-1,2),np.array(c3['wl']).reshape(-1,2); Xg=np.arange(3.2,3.9,.001); gx=lambda y,z: float(Xg[(body.field(Xg,0*Xg+abs(y),0*Xg+z)<0).nonzero()[0].max()]); V=[]
    for k,(u,l) in enumerate(zip(U,L_)):
        t=k/(len(U)-1); w=.052*math.sin(math.pi*min(1,.18+t*.55))*(1-.55*t); a_,b_=gx(*u),gx(*l); m_=(u+l)/2; V+=[(a_-.03,-u[0],u[1]),(a_+w*.55,-u[0],u[1]-.001),(max(a_,b_)+w,-m_[0],m_[1]),(b_+w*.45,-l[0],l[1]),(b_-.03,-l[0],l[1])]
    n=len(U); Fw=[(5*k+j,5*k+j+1,5*k+j+6,5*k+j+5) for k in range(n-1) for j in range(4)]+[(0,1,2,3,4),tuple(5*(n-1)+j for j in (4,3,2,1,0))]; wm=mat('wing',(.0035,.0035,.0045),.08)
    for s in (-1,1):
        o=obj('wing',[(x,y*s*-1,z) for x,y,z in V],Fw if s<0 else [tuple(reversed(f)) for f in Fw],wm); d_=o.modifiers.new('s','SUBSURF'); d_.levels=d_.render_levels=2
    fl=mat('flap',(.013,.013,.014),.6)
    for s in (-1,1): rbox((3.655,s*.752,.295),(.014,.165,.235),fl,.006,(0,.16,0)); rbox((1.165,s*.800,.205),(.012,.130,.130),fl,.005,(0,.14,0))
    rbox((c3['stop'][0]+.075,0,c3['stop'][2]+.012),(.030,.275,.030),mat('stop',(.25,.004,.006),.15,0,1.,((1,.02,.02),BY(dawn=.04,night=.4))),.004)
    bpy.ops.mesh.primitive_cylinder_add(radius=.0028,depth=.22,location=(1.98,0,1.545),rotation=(0,.95,0)); bpy.context.object.data.materials.append(sat); rbox((1.90,0,1.487),(.07,.03,.018),sat,.008)
