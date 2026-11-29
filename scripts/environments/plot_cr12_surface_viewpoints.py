"""WORLD survey views of the original workpiece and the frozen R6 optical axes."""
import argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
from analyze_cr12_surface_domain import CONFIG,read
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_layout_b_workpiece import geometry
from _cr12_surface_viewpoints import component_labels


def draw(path):
    scene=load_training_scenario(CONFIG/'execution.json',240)
    _,mesh,vertices=geometry(scene)
    faces=np.asarray(mesh.faces)
    labels=component_labels(faces,len(vertices))
    base,extra=[read(CONFIG/(key+'_manifest.json'))['generation_stats'] for key in ('pool','supplement')]
    selected=[np.array(r['camera_world']) for r in read(CONFIG/'final_targets.json')]
    orig=np.array([v['camera_world_m'] for v in base['candidates']+extra['candidates']])
    hit=np.array([v['target_world_m'] for v in base['candidates']+extra['candidates']])
    palette=['#993719','#6A379C','#215CA0','#943C64']
    fig,axes=plt.subplots(2,1,figsize=(10,10))
    fig.subplots_adjust(left=.085,right=.985,bottom=.075,top=.865,hspace=.38)
    fig.suptitle('CR12   /   Surface viewpoints in WORLD',x=.085,y=.975,ha='left',size=20)
    fig.text(.085,.923,'32 optical origins  ·  4 selected tasks  ·  0.300 m centre distance',size=12)
    for ax,idx,title in zip(axes,([0,2],[0,1]),('Elevation   /   X–Z','Plan   /   X–Y')):
        for is_skin,color in ((False,'#d5d9de'),(True,'#90c1b6')):
            triangles=vertices[faces[(labels==base['component'])==is_skin]][:,:,idx]
            ax.add_collection(PolyCollection(triangles,facecolors=color,edgecolors='none',antialiased=False))
        for eye,point in zip(orig,hit):
            a,b=eye[idx],point[idx]
            ax.plot([a[0],b[0]],[a[1],b[1]],lw=.9,color='#314b52')
            ax.scatter(*a,s=14,facecolor='white',edgecolor='#314b52',linewidth=.8,zorder=4)
        for i,c in enumerate(selected):
            a=c[idx,3]
            b=a+.3*c[idx,0]
            ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='-|>',color=palette[i],lw=1.7))
            ax.scatter(*a,s=46,color=palette[i],edgecolor='white',zorder=6)
            ax.annotate(f't{i}',a,xytext=((-21 if i in (0,2) else 7),8),textcoords='offset points',
                weight='bold',color=palette[i],zorder=7,bbox=dict(facecolor='white',edgecolor='none',pad=.5,alpha=.85))
        ax.autoscale_view()
        ax.set_aspect('equal',adjustable='box')
        ax.set_xlabel('WORLD X  (m)')
        ax.set_ylabel('WORLD '+('Z' if idx[1]==2 else 'Y')+'  (m)')
        ax.set_title(title,loc='left',fontsize=13)
        ax.spines[['right','top']].set_visible(False)
    fig.legend(handles=[Patch(color='#90c1b6',label='Selected curved panel'),Patch(color='#d5d9de',label='Other OBJ parts, including frame'),
        Line2D([],[],marker='o',markerfacecolor='white',markersize=5,color='#314b52',label='Candidate origin and sightline')],
        loc='lower center',ncol=3,frameon=False)
    fig.savefig(path,dpi=175,facecolor='white')
    plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    draw(parser.parse_args().output)
