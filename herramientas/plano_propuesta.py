import json, math, sys
import numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon, FancyBboxPatch
sys.path.insert(0,'/home/claude/rc'); from layout import LAYOUT
D=json.load(open('/home/claude/rc/site.json')); UH,VH,O=map(np.array,(D['uh'],D['vh'],D['O']))
uv=lambda p:((p[0]-O[0])*UH[0]+(p[1]-O[1])*UH[1],(p[0]-O[0])*VH[0]+(p[1]-O[1])*VH[1])
SITE=[uv(p) for p in D['site']]
C=dict(lote='#e8ead9',calle='#c9c4b8',cesped='#9cc46a',paseo='#d9c7a3',agua='#3fb6c9',deck='#c8a27a',techo='#8a6a45',juegos='#f0a35e',piedra='#9b8f80',palma='#2f6b2a',texto='#163029',fuego='#e0662c',zen='#d8d2c0',arbol='#3d7a34')
plt.rcParams['font.family']='DejaVu Sans'
fig=plt.figure(figsize=(16,15),dpi=130); fig.patch.set_facecolor('#f6f5ee')
axes=[fig.add_axes([0.03,0.66,0.94,0.27]),fig.add_axes([0.03,0.30,0.6,0.30]),fig.add_axes([0.66,0.30,0.31,0.30])]
fig.text(0.03,0.965,'Lima Jardín · Propuesta de distribución de áreas comunes',fontsize=22,weight='bold',color=C['texto'])
fig.text(0.03,0.945,'REDESA · Concepto para revisión · Medidas aproximadas en metros · Norte hacia arriba (eje de la avenida)',fontsize=11,color='#55665f')
for ax,(k,Z) in zip(axes,LAYOUT.items()):
    u0,u1,v0,v1=Z['bbox']; ax.set_xlim(u0,u1); ax.set_ylim(v0,v1); ax.set_aspect('equal'); ax.axis('off')
    ax.set_title(Z['titulo'],loc='left',fontsize=13,weight='bold',color=C['texto'])
    ax.add_patch(Rectangle((u0,v0),u1-u0,v1-v0,color=C['calle'],zorder=0))
    ax.add_patch(Polygon(SITE,closed=True,color=C['cesped'],zorder=0.5))
    for l in D['lots']:
        ax.add_patch(Polygon([uv(p) for p in l['poly']],closed=True,fc=C['lote'],ec='#b9bba8',lw=0.6,zorder=1))
    ax.add_patch(Polygon(SITE,closed=True,fill=False,ec='#6d5f4c',lw=3,zorder=6))
    for (typ,p,lab) in Z['items']:
        if typ=='paseo':
            pts=np.array(p['pts']); ax.plot(pts[:,0],pts[:,1],color=C['paseo'],lw=p['w']*7,solid_capstyle='round',zorder=2)
        elif typ in ('deck',):
            a,b,c,d=p['rect']; ax.add_patch(Rectangle((a,c),b-a,d-c,color=C['deck'],zorder=2.2))
        elif typ=='alberca':
            a,b,c,d=p['rect']; ax.add_patch(Rectangle((a,c),b-a,d-c,fc=C['agua'],ec='#e8e2d4',lw=3,zorder=3))
            if 'asoleadero' in p: s0,s1=p['asoleadero']; ax.add_patch(Rectangle((s0,c),s1-s0,d-c,fc='#8ad8e3',ec='none',zorder=3.1))
        elif typ=='jacuzzi':
            ax.add_patch(Circle(p['c'],p['r'],fc=C['agua'],ec='#e8e2d4',lw=2.5,zorder=3))
        elif typ=='chapo':
            a,b,c,d=p['rect']; ax.add_patch(FancyBboxPatch((a,c),b-a,d-c,boxstyle='round,pad=0,rounding_size=1.5',fc='#7fd0dc',ec='#e8e2d4',lw=2,zorder=3))
            for x in np.linspace(a+1,b-1,4):
                for y in np.linspace(c+1,d-1,3): ax.add_patch(Circle((x,y),0.18,color='white',zorder=3.2))
        elif typ=='juegos':
            a,b,c,d=p['rect']; ax.add_patch(FancyBboxPatch((a,c),b-a,d-c,boxstyle='round,pad=0,rounding_size=1.2',fc=C['juegos'],ec='#c9773a',lw=1.5,zorder=3))
        elif typ in ('palapa','gazebo','temazcal','fogatero','fuente','arbol'):
            col={'gazebo':'#4a4a4a','palapa':C['techo'],'temazcal':'#b0703f','fogatero':'#9b8f80','fuente':C['agua'],'arbol':C['arbol']}[typ]
            ax.add_patch(Circle(p['c'],p['r'],fc=col,ec='#ffffff' if typ!='arbol' else 'none',lw=1.2,zorder=3,alpha=0.95 if typ!='arbol' else 0.7))
            if typ=='fogatero': ax.add_patch(Circle(p['c'],0.6,color=C['fuego'],zorder=3.3))
            if typ=='fuente': ax.add_patch(Circle(p['c'],p['r']+0.8,fill=False,ec='#c8b89a',lw=4,zorder=2.9))
        elif typ in ('club','pergola','asadores','banos'):
            a,b,c,d=p['rect']; col={'club':C['techo'],'pergola':'#a8835c','asadores':'#6f6458','banos':'#4e6f8c'}[typ]
            ax.add_patch(Rectangle((a,c),b-a,d-c,fc=col,ec='white',lw=1.2,zorder=3,hatch='///' if typ=='pergola' else None))
        elif typ=='plaza':
            a,b,c,d=p['rect']; ax.add_patch(Rectangle((a,c),b-a,d-c,fc=C['paseo'],ec='#c8b89a',lw=1.5,zorder=2.5))
        elif typ=='zen':
            a,b,c,d=p['rect']; ax.add_patch(Rectangle((a,c),b-a,d-c,fc=C['zen'],ec='none',zorder=2.1))
        elif typ=='cascada':
            a,b,c,d=p['rect']; ax.add_patch(Rectangle((a,c),b-a,d-c,fc=C['piedra'],zorder=3)); a,b,c,d=p['espejo']; ax.add_patch(Rectangle((a,c),b-a,d-c,fc=C['agua'],ec='#e8e2d4',lw=2,zorder=3))
        elif typ=='camastros':
            for x in np.linspace(p['u0'],p['u1'],p['n']): ax.add_patch(Rectangle((x-0.35,p['v']-0.9),0.7,1.8,fc='white',ec='#999',lw=0.5,zorder=3.4))
        elif typ=='palmar':
            for (x,y) in p['pts']:
                for k2 in range(7):
                    a2=k2*2*math.pi/7; ax.plot([x,x+1.3*math.cos(a2)],[y,y+1.3*math.sin(a2)],color=C['palma'],lw=1.6,zorder=4)
        if lab:
            if 'c' in p: x,y=p['c']
            elif 'rect' in p: a,b,c,d=p['rect']; x,y=(a+b)/2,(c+d)/2
            else: x,y=np.mean(np.array(p['pts']),0)
            if typ=='paseo': x,y=p['pts'][1][0]+2,p['pts'][1][1]-0.1
            if typ=='palmar': x,y=310,-13.8
            ax.text(x,y,lab,ha='center',va='center',fontsize=8.5 if k=='sur' else 9.5,weight='bold',color='white' if typ in ('alberca','club','pergola','palapa','gazebo','temazcal','asadores','fuente','banos') else C['texto'],zorder=8,
                    bbox=None if typ in ('alberca','club','pergola','palapa','gazebo','temazcal','asadores','fuente','banos') else dict(boxstyle='round,pad=0.2',fc='#ffffffcc',ec='none'))
    sb=10; ax.plot([u0+1,u0+1+sb],[v0+0.6,v0+0.6],color='k',lw=3,zorder=9); ax.text(u0+1+sb/2,v0+1.4 if k!='sur' else v0+1.0,'10 m',ha='center',fontsize=8,zorder=9)
ax=fig.add_axes([0.03,0.03,0.94,0.24]); ax.axis('off')
txt=("Idea rectora: un parque lineal tipo resort, con un paseo que une 'salas' al aire libre en lugar de amenidades sueltas.\n\n"
"• Parque sur (F3 y F2): llegando por cada calle se ve un remate: una plaza con una primavera en flor y bancas (calle 64) y una fuente (calle 114).\n"
"   Al centro, la casa club de vidrio con techo de teja (sala, cocineta y baños H/M), alberca principal de 18 m con asoleadero, jacuzzi y camastros.\n"
"   Poniente: zona infantil ampliada (22 × 6 m) con torres, resbaladillas y columpios, gazebo lounge para papás y asadores. Oriente: terraza comedor, asadores y lounge con fogatero.\n"
"• Área verde 1 (F1): club de bienestar: temazcal con jardín zen, palapa lounge, baños, asadores y una segunda alberca de 21 m con jacuzzi rodeada de 15 palmas.\n"
"• Área verde 2: terraza mirador con alberca de 14 m, pérgola lounge, fogatero, baños H/M y una parota como árbol emblema.\n\n"
"Pendiente de validar con el desarrollador: medidas finales de albercas, baños (casa club y áreas verdes 1 y 2) y la normativa de áreas de donación.")
ax.text(0,1,txt,va='top',fontsize=11.5,color=C['texto'],linespacing=1.5)
fig.savefig('/home/claude/rc/plano_propuesta.png',facecolor=fig.get_facecolor())
