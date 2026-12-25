import bpy,sys,os,math,json,numpy as np; R=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,R); import body
import addon_utils; addon_utils.enable('cycles')
T=json.load(open(R+'/traced.json')); DRAFT=os.environ.get('DRAFT')
def start():
    bpy.ops.wm.read_factory_settings(use_empty=True); addon_utils.enable('cycles'); S=bpy.context.scene; S.render.engine='CYCLES'; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices(); [setattr(d,'use',d.type=='METAL') for d in p.devices]
    S.cycles.device='GPU'; S.cycles.use_denoising=True; S.render.film_transparent=True; S.view_settings.view_transform='AgX'; return S
def mat(n,c,ro=.4,me=0.,coat=0.,em=None):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=ro; b.inputs['Metallic'].default_value=me; b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=.03
    if em: b.inputs['Emission Color'].default_value=(*em[0],1); b.inputs['Emission Strength'].default_value=em[1]
    return m
def obj(n,v,f,m,par=None,smooth=True):
    d=bpy.data.meshes.new(n); d.from_pydata([tuple(map(float,x)) for x in v],[],[tuple(map(int,x)) for x in f]); d.validate(); (d.shade_smooth if smooth else d.shade_flat)(); o=bpy.data.objects.new(n,d); bpy.context.collection.objects.link(o); d.materials.append(m); o.parent=par; return o
def shell(night=False):
    """The painted body, its materials chosen per point by the masks."""
    v,q=body.mesh(.014 if DRAFT else .0075); o=obj('body',v,q,mat('x',(1,1,1))); d=o.data; li=np.empty(len(d.loops),np.int32); d.loops.foreach_get('vertex_index',li); w=np.array(v)[li]; A=np.abs(w[:,1])
    for n,a,b,wd in (('f',A+w[:,0],w[:,2],2.2),('s',w[:,0],w[:,2],4.1),('r',A+3.99-w[:,0],w[:,2],1.8),('t',A,w[:,0],1.)):
        u=d.uv_layers.new(name=n); u.data.foreach_set('uv',np.c_[a/wd,b/1.6 if n!='t' else b].astype(np.float32).ravel())
    m=bpy.data.materials.new('car'); m.use_nodes=True; t=m.node_tree; N,L=t.nodes,t.links; N.clear(); out=N.new('ShaderNodeOutputMaterial'); pos=N.new('ShaderNodeSeparateXYZ'); L.new(N.new('ShaderNodeNewGeometry').outputs['Position'],pos.inputs[0])
    def M(op,a,b=None):
        k=N.new('ShaderNodeMath'); k.operation=op; k.use_clamp=op in('MULTIPLY','ADD','MAXIMUM')
        for i,x in enumerate((a,b)):
            if x is None: continue
            if isinstance(x,(int,float)): k.inputs[i].default_value=x
            else: L.new(x,k.inputs[i])
        return k.outputs[0]
    fx=M('LESS_THAN',pos.outputs[0],1.02); rx=M('GREATER_THAN',pos.outputs[0],3.42)
    def img(n):
        k=N.new('ShaderNodeTexImage'); k.image=bpy.data.images.load(f'{R}/masks/m_{n}.png'); k.image.colorspace_settings.name='Non-Color'; k.extension='CLIP'; u=N.new('ShaderNodeUVMap'); u.uv_map=n[0]; L.new(u.outputs[0],k.inputs[0]); c=k.outputs[0]; return M('MULTIPLY',c,fx if n[0]=='f' else rx) if n[0] in 'fr' else c
    def P(c,ro,me=0.,coat=0.,em=0.,ec=(1,1,1),nrm=None):
        b=N.new('ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=ro; b.inputs['Metallic'].default_value=me; b.inputs['Coat Weight'].default_value=coat; b.inputs['Coat Roughness'].default_value=.02; b.inputs['Emission Color'].default_value=(*ec,1); b.inputs['Emission Strength'].default_value=em
        if nrm is not None: L.new(nrm,b.inputs['Normal'])
        return b
    gaps=M('MAXIMUM',img('sgap'),img('rgap')); edge=M('MAXIMUM',M('MAXIMUM',img('fblack'),img('sblack')),img('rblack')); hgt=M('MAXIMUM',gaps,M('MULTIPLY',edge,.6)); bp=N.new('ShaderNodeBump'); bp.invert=True; bp.inputs['Distance'].default_value=.006; bp.inputs['Strength'].default_value=.9; L.new(hgt,bp.inputs['Height'])
    paint=P((.060,.070,.083),.36,.55,.9,nrm=bp.outputs[0]); cur=paint
    def over(sh,fac):
        nonlocal cur; k=N.new('ShaderNodeMixShader'); L.new(fac,k.inputs[0]); L.new(cur.outputs[0],k.inputs[1]); L.new(sh.outputs[0],k.inputs[2]); cur=k
    black=P((.005,.005,.006),.30,0,.25); glass=P((.020,.025,.030),.015,0,1.); over(P((.004,.004,.005),.8),gaps); over(black,edge); over(glass,img('sglass'))
    # windscreen and tailgate glass
    def band(x,a,b): return M('MULTIPLY',M('GREATER_THAN',x,a),M('LESS_THAN',x,b))
    A_=M('ABSOLUTE',pos.outputs[1]); q=M('MULTIPLY',A_,A_); q=N.new('ShaderNodeMath'); q.operation='MULTIPLY'; L.new(A_,q.inputs[0]); L.new(A_,q.inputs[1]); q=q.outputs[0]
    def lin(x,k,c): z=N.new('ShaderNodeMath'); z.operation='MULTIPLY_ADD'; L.new(x,z.inputs[0]); z.inputs[1].default_value=k; z.inputs[2].default_value=c; return z.outputs[0]
    def sub(a,b): z=N.new('ShaderNodeMath'); z.operation='SUBTRACT'; L.new(a,z.inputs[0]); L.new(b,z.inputs[1]); return z.outputs[0]
    zz,xx=pos.outputs[2],pos.outputs[0]; ws=M('MULTIPLY',M('MULTIPLY',M('GREATER_THAN',zz,1.045),M('LESS_THAN',zz,1.452)),M('MULTIPLY',M('LESS_THAN',xx,1.98),M('LESS_THAN',A_,lin(zz,-.36,1.045)))); over(black,M('MULTIPLY',M('MULTIPLY',M('GREATER_THAN',zz,1.022),M('LESS_THAN',zz,1.468)),M('MULTIPLY',M('LESS_THAN',xx,2.0),M('LESS_THAN',A_,lin(zz,-.36,1.062))))); over(glass,ws)
    hg=M('MULTIPLY',M('MULTIPLY',M('GREATER_THAN',zz,1.07),M('LESS_THAN',zz,1.352)),M('MULTIPLY',M('GREATER_THAN',xx,3.66),M('LESS_THAN',A_,lin(zz,-.40,1.075)))); over(black,hg); over(glass,M('MULTIPLY',hg,M('GREATER_THAN',zz,1.105)))
    vor=N.new('ShaderNodeTexVoronoi'); vor.feature='DISTANCE_TO_EDGE'; vor.inputs['Randomness'].default_value=0; vor.inputs['Scale'].default_value=30; mp=N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value=(0,0,.785); mp.inputs['Scale'].default_value=(2.2,2.3,1); u=N.new('ShaderNodeUVMap'); u.uv_map='f'; L.new(u.outputs[0],mp.inputs[0]); L.new(mp.outputs[0],vor.inputs[0]); mesh=M('LESS_THAN',vor.outputs['Distance'],.10)
    gr=img('fgrille'); over(P((.002,.002,.002),.9),gr); over(P((.03,.031,.033),.25,.3,.5),M('MULTIPLY',gr,mesh))
    lamp=img('flamp'); over(P((.018,.021,.026),.05,.2,1.),lamp); over(P((.55,.57,.6),.12,1.),img('fbulb')); over(P((.8,.85,.95),.1,0,1.,(60. if night else 1.1),(.80,.88,1.)),img('flight'))
    chrome=P((.62,.63,.65),.10,1.); over(chrome,img('fchrome')); over(chrome,img('schrome')); over(P((.35,.006,.008),.08,0,1.,(14. if night else .25),(1.,.03,.02)),img('rred')); L.new(cur.outputs[0],out.inputs[0]); d.materials.clear(); d.materials.append(m); return o
def lathe(n,prof,m,seg=72,par=None):
    a=np.linspace(0,2*np.pi,seg,endpoint=False); v=[(r*math.cos(t),y,r*math.sin(t)) for r,y in prof for t in a]; k=len(prof); return obj(n,v,[(i*seg+j,i*seg+(j+1)%seg,(i+1)*seg+(j+1)%seg,(i+1)*seg+j) for i in range(k-1) for j in range(seg)],m,par)
def wheel(x,s,ms):
    tyre,rim,dark,face=ms; e=bpy.data.objects.new('wheel',None); bpy.context.collection.objects.link(e); w=body.WR
    lathe('tyre',[(.206,-.085),(.235,-.097),(.275,-.099),(.300,-.088),(w-.002,-.066),(w,-.03),(w,.03),(w-.002,.066),(.300,.088),(.275,.099),(.235,.097),(.206,.085)],tyre,96,e)
    for r in (-.045,-.015,.015,.045): lathe('groove',[(w+.0006,r-.004),(w+.0006,r+.004)],dark,96,e)
    lathe('rim',[(.206,.086),(.214,.092),(.216,.086),(.206,.078),(.196,.070),(.190,.02),(.186,-.08)],rim,96,e); lathe('back',[(.19,-.02),(.0,-.02)],dark,48,e); lathe('disc',[(.135,.0),(.05,.0)],mat('disc',(.35,.35,.36),.35,1.),48,e); lathe('cap',[(.034,.070),(.030,.076),(0,.078)],rim,32,e); lathe('hub',[(.062,.03),(.060,.062),(.034,.070)],face,40,e)
    for i in range(5):
        for k in (-1,1):
            c=2*math.pi*i/5+math.pi/2; P=[]; 
            for r,off,wd,y in ((.045,.20,.013,.066),(.12,.215,.0155,.074),(.203,.235,.021,.082)):
                a=c+k*off*(1 if r>.1 else 1.5); ux,uz=math.cos(a),math.sin(a); nx,nz=-uz,ux; P.append([(r*ux-nx*wd,y,r*uz-nz*wd),(r*ux+nx*wd,y,r*uz+nz*wd),(r*ux+nx*wd*1.25,y-.035,r*uz+nz*wd*1.25),(r*ux-nx*wd*1.25,y-.035,r*uz-nz*wd*1.25)])
            v=[p for ring in P for p in ring]; obj('spokeface',v,[(4*j,4*j+1,4*j+5,4*j+4) for j in range(2)],face,e,False); obj('spokeside',v,[(4*j+a,4*j+(a+1)%4,4*j+4+(a+1)%4,4*j+4+a) for j in range(2) for a in (1,3)],dark,e,False)
    e.location=(x,s*.775,w); e.rotation_euler=(0,.3*x,0 if s>0 else math.pi); return e
def text(s,m,loc,rot,size,ext=.002):
    c=bpy.data.curves.new(s,'FONT'); c.body=s; c.size=size; c.align_x='CENTER'; c.align_y='CENTER'; c.extrude=ext; o=bpy.data.objects.new(s,c); bpy.context.collection.objects.link(o); c.materials.append(m); o.location=loc; o.rotation_euler=rot; return o
def parts(night=False):
    ms=(mat('tyre',(.012,.012,.013),.75),mat('rim',(.04,.042,.046),.25,.8,.5),mat('dark',(.006,.006,.007),.5),mat('face',(.62,.63,.66),.18,1.)); bl=mat('gloss',(.006,.006,.007),.08,0,1.); ch=mat('chrome',(.7,.71,.73),.08,1.)
    for x in body.AX:
        for s in (-1,1): wheel(x,s,ms); lathe('well',[(.345,-.2),(.345,.02)],ms[2],64).location=(x,s*.70,body.WR)
    # floor of the car and inner arches, so no light leaks through
    for a,b,c in ((1.17,2.93,.72),(.25,.44,.5),(3.68,3.8,.5)): obj('floor',[(a,-c,.2),(b,-c,.2),(b,c,.2),(a,c,.2)],[(0,1,2,3)],ms[2])
    for x in body.AX: obj('wall',[(x-.37,-.5,.18),(x+.37,-.5,.18),(x+.37,-.5,.7),(x-.37,-.5,.7),(x-.37,.5,.18),(x+.37,.5,.18),(x+.37,.5,.7),(x-.37,.5,.7)],[(0,1,2,3),(4,5,6,7)],ms[2])
    for s in (-1,1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,radius=1,location=(1.52,s*.965,1.005)); o=bpy.context.object; o.scale=(.082,.118,.072); o.rotation_euler=(0,-.12,s*.22); [setattr(p,'use_smooth',True) for p in o.data.polygons]; o.data.materials.append(bl)
        n=np.array([o_.co[:] for o_ in o.data.vertices]); n[:,0]=np.where(n[:,0]>.25,.25+(n[:,0]-.25)*.1,n[:,0]); o.data.vertices.foreach_set('co',n.astype(np.float32).ravel())
        bpy.ops.mesh.primitive_cube_add(size=1,location=(1.52,s*.845,.955)); o=bpy.context.object; o.scale=(.06,.10,.03); o.rotation_euler=(s*.35,0,0); o.data.materials.append(bl)
        hx,hy,hz=T['handle'][0]; bpy.ops.mesh.primitive_cube_add(size=1,location=(hx,s*(hy+.012),hz)); o=bpy.context.object; o.scale=(.135,.022,.024); b=o.modifiers.new('b','BEVEL'); b.width=.35; b.segments=4; o.data.materials.append(mat('handle',(.050,.058,.069),.42,.45,1.))
    pl=mat('plate',(.02,.02,.022),.4,0,.4); tx=mat('platetext',(.75,.76,.78),.35,.4); z=.485
    obj('plate',[(-.004,-.25,z-.06),(-.004,.25,z-.06),(-.004,.25,z+.06),(-.004,-.25,z+.06)],[(0,1,2,3)],pl,None,False); text('ALTROZ',tx,(-.007,0,z),(math.pi/2,0,-math.pi/2),.082,.001)
    obj('plate2',[(3.995,.25,.57),(3.995,-.25,.57),(3.995,-.25,.69),(3.995,.25,.69)],[(0,1,2,3)],pl,None,False); text('ALTROZ',tx,(3.999,0,.63),(math.pi/2,0,math.pi/2),.082,.001); text('A L T R O Z',ch,(3.972,0,.835),(math.pi/2-.2,0,math.pi/2),.05,.003)
    for x,zz,r in ((.006,T['logo'][0][2],-math.pi/2),(3.925,.985,math.pi/2)):
        bpy.ops.mesh.primitive_torus_add(major_radius=.052,minor_radius=.0055,major_segments=48,minor_segments=10,location=(x,0,zz),rotation=(math.pi/2,0,r)); o=bpy.context.object; o.scale=(1.12,.92,1); o.data.materials.append(ch); [setattr(p,'use_smooth',True) for p in o.data.polygons]; text('T',ch,(x,0,zz),(math.pi/2,0,r),.085,.004)
    bpy.ops.mesh.primitive_cylinder_add(radius=.0035,depth=.24,location=(3.30,0,1.56),rotation=(0,1.05,0)); bpy.context.object.data.materials.append(bl)
def world(name,st,rotz=0.):
    S=bpy.context.scene; w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; n=w.node_tree.nodes; t=n.new('ShaderNodeTexEnvironment'); t.image=bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'),f'datafiles/studiolights/world/{name}.exr')); m=n.new('ShaderNodeMapping'); m.inputs['Rotation'].default_value=(0,0,rotz); c=n.new('ShaderNodeTexCoord'); l=w.node_tree.links; l.new(c.outputs['Generated'],m.inputs[0]); l.new(m.outputs[0],t.inputs[0]); l.new(t.outputs[0],n['Background'].inputs[0]); n['Background'].inputs[1].default_value=st
def area(loc,to,size,e,c=(1,1,1)):
    from mathutils import Vector; a=bpy.data.lights.new('a','AREA'); a.shape='RECTANGLE'; a.size,a.size_y=size; a.energy=e; a.color=c; o=bpy.data.objects.new('a',a); bpy.context.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
def camera(loc,to=None,rot=None,fpx=1131,w=720,h=540):
    from mathutils import Vector; S=bpy.context.scene; c=bpy.data.cameras.get('cam') or bpy.data.cameras.new('cam'); o=bpy.data.objects.get('cam') or bpy.data.objects.new('cam',c)
    if o.name not in S.collection.objects: S.collection.objects.link(o)
    S.camera=o; c.sensor_width=36; c.sensor_fit='HORIZONTAL'; c.lens=fpx/w*36; o.location=loc; o.rotation_euler=rot if rot is not None else (Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); S.render.resolution_x,S.render.resolution_y=w,h
def ground():
    bpy.ops.mesh.primitive_plane_add(size=30,location=(2,0,0)); bpy.context.object.is_shadow_catcher=True
def shot(n,s=48): S=bpy.context.scene; S.cycles.samples=s; S.render.filepath=f'{R}/{n}.png'; bpy.ops.render.render(write_still=True)
