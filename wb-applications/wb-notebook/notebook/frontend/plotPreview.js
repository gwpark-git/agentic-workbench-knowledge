// An illustrative, kernel-free preview. Only the inserted Python uses Matplotlib.
import {decayAt, lineFit} from './plotRecipes';

const ink='#193343', neutral='#556977', paper='#ffffff';
const short=n=>Number(n.toPrecision(5)).toString();
function limits(series) {
  const lo=Math.min(...series), hi=Math.max(...series);
  const pad=lo===hi ? Math.abs(lo)*.08 || 1 : (hi-lo)*.085;
  if (![lo,hi,pad].every(Number.isFinite) || !(hi+pad>lo-pad))
    throw Error('Rescale this range to display it.');
  return [lo-pad,hi+pad];
}
function tick(n,span) {
  return Math.abs(n)<Math.abs(span)*1e-10 ? '0' : Number(n.toPrecision(3)).toString();
}
function ticks(low,high,n) {
  const step=(high-low)/n, unit=10**Math.floor(Math.log10(step));
  const size=[1,2,2.5,5,10].find(v=>v*unit>=step)*unit;
  // Limit iteration for ranges near the precision of the supplied coordinates.
  const values=[];
  for(let i=0;i<n+2;i++){
    const v=(Math.ceil(low/size)+i)*size;
    if(v>high)break;
    values.push(v);
  }
  return values;
}

export function preview(canvas, kind, state) {
  const {mode,rows,tau,beta,first,last}=state;
  const mono=mode==='monochrome';
  const colors=mono ? ['#181818','#181818'] : ['#185562','#e19752'];
  const ctx=canvas.getContext('2d');
  ctx.setTransform(2,0,0,2,0,0);
  ctx.fillStyle=paper;
  ctx.fillRect(0,0,560,360);
  function text(str,x,y,align='center',size=13,color=neutral) {
    ctx.fillStyle=color;
    ctx.font=size+'px system-ui, sans-serif';
    ctx.textAlign=align;
    ctx.textBaseline='middle';
    ctx.fillText(str,x,y);
  }
  function line(points,color,width=2,dashes=[]) {
    ctx.beginPath();
    for(const [x,y] of points)ctx.lineTo(x,y);
    ctx.strokeStyle=color;
    ctx.lineWidth=width;
    ctx.setLineDash(dashes);
    ctx.stroke();
  }
  function point(x,y,i,open=false) {
    ctx.beginPath();
    if(i===1)ctx.rect(x-3.5,y-3.5,7,7);
    else ctx.arc(x,y,3.8,0,Math.PI*2);
    ctx.setLineDash([]);
    ctx.strokeStyle=colors[i];
    ctx.lineWidth=1.6;
    ctx.fillStyle=open?paper:colors[i];
    ctx.fill();
    ctx.stroke();
  }
  function axes(xs,ys,yLabel,xLabel,top=45,bottom=307) {
    const [x0,x1]=xs,[y0,y1]=ys, left=96,right=522;
    const px=x=>left+(right-left)*(x-x0)/(x1-x0);
    const py=y=>bottom-(bottom-top)*(y-y0)/(y1-y0);
    line([[left,top],[right,top],[right,bottom],[left,bottom],[left,top]],ink,1.35);
    for(const x of ticks(x0,x1,5)){
      line([[px(x),bottom],[px(x),bottom-6]],ink,1);
      if(xLabel)text(tick(x,x1-x0),px(x),bottom+16);
    }
    for(const y of ticks(y0,y1,bottom-top<150?3:5)){
      line([[left,py(y)],[left+6,py(y)]],ink,1);
      text(tick(y,y1-y0),left-10,py(y),'right');
    }
    if(xLabel)text(xLabel,(left+right)/2,343,'center',15,ink);
    ctx.save();ctx.translate(20,(top+bottom)/2);ctx.rotate(-Math.PI/2);
    text(yLabel,0,0,'center',15,ink);ctx.restore();
    const curve=(a,i)=>line(a.map(([x,y])=>[px(x),py(y)]),colors[i],2.65,mono&&i?[8,5]:[]);
    return {px,py,curve};
  }
  function legend(a,b){
    for(const [idx,label] of [a,b].entries()){
      const x=218+idx*116;
      line([[x,21],[x+30,21]],colors[idx],2.4,mono&&idx?[7,4]:[]);
      point(x+15,21,idx);
      text(label,x+40,21,'left',14,ink);
    }
  }
  if(kind==='decay'){
    const {px,py,curve}=axes([0,10],[0,1.05],'Response','Time');
    curve(Array.from({length:501},(_,i)=>[i/50,decayAt(i/50,tau,beta)]),0);
    line([[px(0),py(1/Math.E)],[px(tau),py(1/Math.E)],[px(tau),py(0)]],neutral,1.5,[4,4]);
    point(px(tau),py(1/Math.E),0);
    text('τ = '+tau+'     β = '+beta,309,21,'center',15,ink);
    return 'At t = '+tau+', the response is 1/e ≈ 0.368. At t = 5, it is '+short(decayAt(5,tau,beta))+'.';
  }
  if(kind==='matrix'){
    const data=rows.flat(), min=Math.min(...data), max=Math.max(...data);
    const shade=f=>{
      const g=255-Math.round(240*f);
      if(mono)return 'rgb('+[g,g,g]+')';
      // Schematic gradient only. Python obtains the full map from wb-plot-styles.
      const shades=[[5,31,86],[37,96,98],[127,130,54],[239,154,100],[250,207,246]];
      const j=Math.min(3,Math.floor(f*4));
      return 'rgb('+shades[j].map((v,i)=>Math.round(v+(shades[j+1][i]-v)*(f*4-j)))+')';
    };
    const w=361/rows[0].length,h=266/rows.length;
    rows.forEach((row,i)=>{
      row.forEach((z,j)=>{
        ctx.fillStyle=shade(max===min ? .5 : (z-min)/(max-min));
        ctx.fillRect(73+j*w,38+i*h,w+.25,h+.25);
        if(h>=25 && w>=45 && short(z).length<6)
          text(short(z),73+(j+.5)*w,38+(i+.5)*h,'center',12,
             (mono?z-min>(max-min)*.55:z-min<(max-min)*.52)?paper:ink);
      });
      if(i%Math.ceil(rows.length/9)===0)text(i,59,38+(i+.5)*h);
    });
    for(let i=0;i<rows[0].length;i+=Math.ceil(rows[0].length/10))text(i,73+(i+.5)*w,319);
    text('Column',254,343,'center',15,ink);
    text('Row',43,20,'center',14,ink);
    for(let i=0;i<266;i++){
      ctx.fillStyle=shade(1-i/265);ctx.fillRect(452,38+i,14,1);
    }
    text(short(max),474,43,'left');text(short(min),474,297,'left');
    return rows.length+' × '+rows[0].length+' grid · range '+short(min)+' to '+short(max)+'.';
  }
  const xs=limits(rows.map(r=>r[0]));
  const series=i=>rows.map(r=>[r[0],r[i]]);
  if(kind==='fit'){
    const {m,b,r2,line:fit}=lineFit(rows,first,last);
    const {px,py,curve}=axes(xs,limits([...rows,...fit].map(r=>r[1])),'y','x');
    rows.forEach(([x,y],i)=>point(px(x),py(y),0,i<first-1||i>=last));
    curve(fit,1);
    text('Fit · rows '+first+'–'+last,309,21,'center',14,ink);
    return 'm = '+short(m)+'   ·   b = '+short(b)+'   ·   R² = '+(r2===null?'undefined':short(r2))+
      '   ·   n = '+(last-first+1)+(last-first===1?' · two points determine a line.':'');
  }
  if(kind==='errors'){
    const {px,py}=axes(xs,limits(rows.flatMap(([,y,d])=>[y-d,y+d])),'y','x');
    for(const [x,y,d] of rows){
      const a=px(x),u=py(y+d),v=py(y-d);
      line([[a,u],[a,v]],colors[0]);
      for(const q of [u,v])line([[a-5,q],[a+5,q]],colors[0]);
      point(a,py(y),0);
    }
    return rows.length+' points · bars show y ± error.';
  }
  const separate=kind==='panels';
  const both=separate?null:axes(xs,limits(rows.flatMap(r=>r.slice(1))),'Value','x');
  if(both)legend('A','B');
  for(const i of [0,1]){
    const data=series(i+1);
    const chart=both||axes(xs,limits(data.map(r=>r[1])),i?'B':'A',i?'x':'',i?171:20,i?307:155);
    const pen=separate&&mono?0:i;
    chart.curve(data,pen);
    if(rows.length<=90)data.forEach(([x,y])=>point(chart.px(x),chart.py(y),i));
  }
  return rows.length+' rows · '+(separate?'shared x axis and independent y limits.':'two series on a common scale.');
}
