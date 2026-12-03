"""Draw the four manuscript figures from the accompanying analysis results."""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from plot_style import CONCENTRATION, OUT, SHORTAGE, korean_font, removal_rows, report_rows, scatter_limits

NAVY = '#215665'
AMBER = '#AD552A'
GRAY = '#849498'
GRID = '#DDE4E3'
DPI = 720

def configure():
    name = korean_font()
    plt.rcParams.update({'font.family':name, 'font.size':8, 'axes.linewidth':0.6,
                         'axes.spines.top':False, 'axes.spines.right':False,
                         'axes.edgecolor':'#637277', 'axes.labelcolor':'#203236',
                         'axes.axisbelow':True, 'xtick.color':'#233538', 'ytick.color':'#233538',
                         'xtick.major.size':2.2,'ytick.major.size':2.2})
    OUT.mkdir(exist_ok=True)

def finish(fig, number):
    fig.savefig(OUT / f'fig{number:02}.png', dpi=DPI, facecolor='white')
    plt.close(fig)

def holders_sites():
    groups = pd.read_csv(CONCENTRATION/'ingredient_groups.csv')
    counts = groups.groupby(['holders','site_labels']).size().rename('n').reset_index()
    fig,ax = plt.subplots(figsize=(2.80,2.05))
    fig.subplots_adjust(left=.16,right=.97,top=.84,bottom=.22)
    for floor,ceil_n,area,label in [(1,1,8,'1'),(2,9,22,'2–9'),(10,np.inf,52,'10 이상')]:
        part=counts[counts.n.between(floor,ceil_n)]
        focus=(part.holders>=5)&(part.site_labels==1)
        ax.scatter(part.holders,part.site_labels,s=area,c=np.where(focus,AMBER,NAVY),
                   alpha=.8,edgecolors='white',linewidth=.2,label=label)
    ax.set_xscale('log',base=2);ax.set_yscale('log',base=2)
    x_max, y_max, xticks, yticks = scatter_limits(groups)
    diagonal = [1, min(xticks[-1], yticks[-1])]
    ax.plot(diagonal, diagonal, ls='--', lw=.65, c=GRAY, zorder=0)
    ax.set_xlim(.80, x_max); ax.set_ylim(.72, y_max)
    ax.set_xticks(xticks, [str(t) for t in xticks])
    ax.set_yticks(yticks, [str(t) for t in yticks])
    ax.minorticks_off();ax.grid(color=GRID,lw=.45)
    ax.set_xlabel('허가업체 수(곳)');ax.set_ylabel('등록 제조소 수(곳)')
    ax.legend(title='같은 좌표의 성분군 수',title_fontsize=7.4,loc='lower center',bbox_to_anchor=(.53,.99),
              ncol=3,frameon=False,fontsize=7.2,handletextpad=.08,columnspacing=.8,borderpad=0)
    finish(fig,1)

def removal():
    d=removal_rows()
    x=np.arange(len(d));fig,ax=plt.subplots(figsize=(2.80,2.11))
    fig.subplots_adjust(left=.18,right=.99,top=.82,bottom=.22)
    for offset,col,values,label,fmt in [(-.18,NAVY,d.targeted,'연결 품목 수 상위','.0f'),(.18,GRAY,d.random_mean,'무작위 평균','.1f')]:
        ax.bar(x+offset,values,.33,color=col,label=label)
        for at,v in zip(x+offset,values):ax.text(at,v+15,format(v,fmt),ha='center',fontsize=7.4)
    ax.set_xticks(x,d.k.astype(str));ax.set_xlabel('제거한 등록 제조소 수(곳)')
    ax.set_ylabel('모든 연결을 잃은 품목 수(개)',fontsize=7.7)
    upper = max(950, d[['targeted','random_mean']].max().max() * 1.15)
    ax.set_yticks(np.arange(0, upper, 200)); ax.set_ylim(0, upper); ax.grid(axis='y',color=GRID,lw=.45)
    ax.legend(loc='lower center',bbox_to_anchor=(.50,1.0),ncol=2,frameon=False,fontsize=7.3,handlelength=1,columnspacing=.8)
    finish(fig,2)

def report_groups():
    d=report_rows()
    d['percent']=100*d.numerator/d.denominator
    groups=['single_holder','observed_sharing','site_reported']
    labels=['단일 허가업체군','제조소 공유군','제조소 기재 품목']
    fig,ax=plt.subplots(figsize=(2.80,1.90))
    fig.subplots_adjust(left=.37,right=.93,top=.78,bottom=.23)
    for y,indicator in zip([2,1,0],groups):
        part=d[d.indicator==indicator].set_index('cohort').percent
        a,b=part['linked'],part['unlinked']
        ax.plot([a,b],[y,y],lw=1.4,color='#A8B4B4',zorder=1)
        for x,v,c,marker in [(a,a,NAVY,'o'),(b,b,AMBER,'s')]:
            ax.plot(x,y,marker,c=c,ms=4.1,zorder=3)
            ax.text(x,y+.17,f'{v:.1f}',color=c,ha='center',va='bottom',fontsize=7.6)
    ax.set_xlim(-2,100);ax.set_ylim(-.29,2.62);ax.set_xticks([0,25,50,75,100]);ax.set_xlabel('해당 비율(%)')
    ax.set_yticks([2,1,0],labels,fontsize=7.7);ax.spines['left'].set_visible(False);ax.tick_params(axis='y',length=0)
    ax.grid(axis='x',color=GRID,lw=.5)
    legend=[Line2D([],[],color=NAVY,marker='o',linestyle='None',ms=5,label='보고 연결군'),
            Line2D([],[],color=AMBER,marker='s',linestyle='None',ms=5,label='미연결군')]
    fig.legend(handles=legend,loc='upper center',bbox_to_anchor=(.53,1.01),ncol=2,frameon=False,fontsize=7.7,handletextpad=.15)
    finish(fig,3)

def patterns():
    df = pd.read_csv(SHORTAGE / 'feature_means.csv').query("scenario == 'primary_30'").set_index('feature')
    fig, axes = plt.subplots(2, 1, figsize=(2.80, 2.55))
    fig.subplots_adjust(left=.15, right=.98, bottom=.16, top=.90, hspace=1.12)
    measures = [
        ('holder_spread', '업체 다양성', 1, [0, .5, 1], 1.18),
        ('ingredient_repeat', '동일 성분 조합 비율(%)', 100, [0, 20, 40], 54),
    ]
    categories = ['날짜 재배치', '보고 예상일', '제조소 제거']
    for ax, (feature, title, factor, ticks, upper) in zip(axes, measures):
        row = df.loc[feature]
        values = row[['shuffled_window_mean', 'report_window_mean', 'size_matched_factory_mean']].to_numpy() * factor
        ax.bar(range(3), values, color=[GRAY, AMBER, NAVY], width=.51)
        ax.set_title(title, loc='left', fontsize=8.4, pad=4, fontweight='normal')
        ax.set_xticks(range(3), categories, fontsize=7.5)
        ax.set_yticks(ticks)
        if values.max() > upper * .92:
            upper = values.max() * 1.10
        ax.set_ylim(0, upper)
        ax.tick_params(length=0, pad=2)
        ax.grid(axis='y', color=GRID, lw=.5)
        ax.spines['left'].set_visible(False)
        for x, value in enumerate(values):
            label = format(value, '.3f' if factor == 1 else '.2f')
            ax.text(x, value + upper*.015, label, ha='center', va='bottom', fontsize=7.8)
    axes[-1].set_xlabel('비교 집단', fontsize=7.8, labelpad=2)
    finish(fig, 4)

if __name__ == '__main__':
    configure()
    holders_sites()
    removal()
    report_groups()
    patterns()
