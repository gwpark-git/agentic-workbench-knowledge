// Numeric input only. Notebook source never contains unparsed form text.
const series = [
  [0,0.12,0.09], [1,0.45,0.23], [2,0.68,0.41], [3,0.82,0.58],
  [4,0.90,0.70], [5,0.96,0.77], [6,0.98,0.82]
];
export const recipes = {
  compare: {title:'Compare Series', columns:'x, A, B', sample:series,
    description:'Two series on the same axes. Markers distinguish A and B in print.'},
  errors: {title:'Error Bars', columns:'x, y, error', sample:[
    [0,0.2,0.08], [1,0.55,0.11], [2,0.8,0.06], [3,1.3,0.19], [4,1.46,0.14], [5,1.72,0.1]],
    description:'Symmetric vertical errors supplied by you. State their meaning and units in the note.'},
  panels: {title:'Stacked Panels', columns:'x, A, B', sample:series,
    description:'Separate y scales with a shared x axis. Each panel keeps its original values.'},
  matrix: {title:'Heatmap', columns:'Rectangular grid', sample:[
    [0,1,2,2,1,0,0], [1,3,5,4,3,1,0], [2,4,7,9,6,2,1], [1,2,4,6,7,4,3], [0,1,1,3,5,5,4]],
    description:'Row 0 at the top. Each tile represents one value. The color scale spans the supplied grid.'},
  decay: {title:'Relaxation Explorer', interactive:true,
    description:'Explore f(t) = exp[−(t/τ)ᵝ]. At t = τ the response is 1/e for every β.'},
  fit: {title:'Linear Fit Window', interactive:true, columns:'x, y', sample:[
    [0,0.1],[1,1.1],[2,1.7],[3,2.4],[4,3.2],[5,4.1],[6,4.5],[7,4.8],[8,4.9],[9,5.1]],
    description:'Fit y = mx + b by ordinary least squares over consecutive rows, with equal weights.'}
};

export const asText = rows => rows.map(row=>row.join(', ')).join('\n');

export function parseRows(kind, text) {
  const shape = recipes[kind]?.columns;
  if (!shape || text.length>65536) throw Error('Use up to 65,536 characters.');
  const lines = text.trim().split(/\r\n?|\n/);
  const grid = kind==='matrix';
  const limit = grid ? 48 : 1000;
  if (lines.length < 2 || lines.length > limit || lines.some(line=>!line.trim()))
    throw Error('Use 2 to '+limit+' numeric rows without a header or blank lines.');
  let width = grid ? null : shape.split(',').length;
  const rows = lines.map((line,i)=>{
    const fields = line.includes(',') ? line.split(',').map(s=>s.trim()) : line.trim().split(/\s+/);
    if (grid && width===null) width=fields.length;
    if (width<2 || width>48 || width!==fields.length)
      throw Error('Row '+(i+1)+' · '+(grid?'Use an equal width of 2 to 48 columns.':'Expected '+shape+'.'));
    const row=fields.map(s=>{
      if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$/.test(s))
        throw Error('Row '+(i+1)+' · Use decimal numbers only, with an optional exponent.');
      const v=Number(s);
      if (!Number.isFinite(v) || Math.abs(v)>1e60 || (v===0 ? /[1-9]/.test(s.split(/[eE]/)[0]) : Math.abs(v)<1e-60) ||
          (Number.isInteger(v) && !Number.isSafeInteger(v) && !/[eE]/.test(s)))
        throw Error('Row '+(i+1)+' · Rescale the data for a double-precision preview.');
      return v;
    });
    if (kind==='errors' && row[2]<0) throw Error('Row '+(i+1)+' · Error magnitudes must be nonnegative.');
    return row;
  });
  if (kind==='fit' && rows.some(([x],i)=>i && x<=rows[i-1][0]))
    throw Error('For a fit, put x in strictly increasing order. No rows were sorted or combined.');
  return rows;
}

export function lineFit(rows, first, last) {
  if (!Number.isInteger(first)||!Number.isInteger(last)||first<1||last>rows.length||last<=first)
    throw Error('Choose at least two rows. The last row must follow the first.');
  const data=rows.slice(first-1,last);
  const sum=fn=>data.reduce((s,[x,y])=>s+fn(x,y),0);
  const x0=data[0][0], y0=data[0][1];
  // Center offsets first so large, common coordinate offsets do not set the slope.
  const dx=sum(x=>x-x0)/data.length, dy=sum((x,y)=>y-y0)/data.length;
  const xx=sum(x=>(x-x0-dx)**2), yy=sum((x,y)=>(y-y0-dy)**2);
  const xy=sum((x,y)=>(x-x0-dx)*(y-y0-dy));
  const m=xy/xx, b=y0+dy-m*(x0+dx);
  const at=x=>y0+dy+m*(x-x0-dx);
  const r2=yy===0 ? null : Math.max(0, Math.min(1, xy**2/(xx*yy)));
  return {m,b,r2,line:[data[0][0],data.at(-1)[0]].map(x=>[x,at(x)])};
}

export const decayAt=(t,tau,beta)=>Math.exp(-((t/tau)**beta));
const indent=(block,n)=>block.split('\n').map(line=>line?' '.repeat(n)+line:'').join('\n');

// These literals use the same style API as the plotting references. No pyplot
// globals or widget-only figures. A normal display_data PNG survives a save.
const artists = {
  compare:`x, a, b = rows.T
ax.plot(x, a, marker="o", label="A")
ax.plot(x, b, marker="s", label="B")
ax.set(xlabel="x", ylabel="Value")
ax.legend(frameon=False)
caption = f"A and B on a common scale · {len(x)} points per series"`,
  errors:`x, y, error = rows.T
ax.errorbar(x, y, yerr=error, fmt="o", capsize=4)
ax.set(xlabel="x", ylabel="y")
caption = f"{len(x)} points with supplied symmetric errors"`,
  panels:`x, a, b = rows.T
top, bottom = ax
top.plot(x, a, marker="o")
bottom.plot(x, b, marker="s", color="C1")
top.set(ylabel="A")
bottom.set(xlabel="x", ylabel="B")
caption = f"A and B, shared x axis · {len(x)} points per panel"`,
  matrix:`from matplotlib.colors import ListedColormap
from wb_plot_styles import batlow_colors
colors = ListedColormap(batlow_colors(np.linspace(0, 1, 256))) if mode == "color" else "Greys"
image = ax.imshow(rows, cmap=colors, interpolation="nearest", aspect="auto", origin="upper")
ax.set(xlabel="Column", ylabel="Row")
fig.colorbar(image, ax=ax, label="Value")
caption = f"Grid {rows.shape[0]} × {rows.shape[1]} · {rows.min():.5g} to {rows.max():.5g}"`,
  decay:`t = np.linspace(0, 10, 501)
ax.plot(t, np.exp(-((t / tau) ** beta)))
ax.plot([0, tau, tau], [1/np.e, 1/np.e, 0], "k:", lw=1.2)
ax.plot(tau, 1/np.e, "ko", ms=5)
ax.set(xlabel="Time", ylabel="Response", xlim=(0, 10), ylim=(0, 1.05),
       title=f"Relaxation   τ = {tau:g}   β = {beta:g}")
caption = f"Relaxation · τ = {tau:g}, β = {beta:g}, f(5) = {np.exp(-((5 / tau) ** beta)):.5g}"`,
  fit:`x, y = rows.T
first, last = window  # One-based, inclusive
ax.plot(x, y, "o", label="Data", mfc="white")
ax.set(xlabel="x", ylabel="y")
if 1 <= first < last <= len(x) and np.all(np.diff(x) > 0):
    u, v = x[first-1:last], y[first-1:last]
    dx, dy = u - u[0], v - v[0]
    cx, cy = dx - dx.mean(), dy - dy.mean()
    slope = (cx @ cy) / (cx @ cx)
    intercept = v[0] + dy.mean() - slope * (u[0] + dx.mean())
    r2 = "undefined" if cy @ cy == 0 else f"{(cx @ cy)**2 / ((cx @ cx)*(cy @ cy)):.5g}"
    ax.plot(u, v, "o", color="C0")
    ax.plot(u, v[0] + dy.mean() + slope * cx, label=f"Fit · rows {first}–{last}")
    ax.legend(frameon=False)
    result = f"m = {slope:.5g}   b = {intercept:.5g}   R² = {r2}"
    ax.set_title(result, fontsize=11)
    caption = f"Fit · rows {first}–{last}, n = {len(u)} · {result}"
    if len(u) == 2:
        caption += " · two points determine a line"
else:
    caption = "Choose at least two rows with strictly increasing x"
    ax.set_title(caption, fontsize=11)`
};

function controls(kind, state) {
  if (kind==='decay') {
    const {tau,beta}=state;
    if (![tau,beta].every(Number.isFinite) || tau<0.2 || tau>8 || beta<0.2 || beta>2)
      throw Error('Check τ and β.');
    return {
      args:'tau, beta', start:tau+', '+beta,
      widgets:`tau = FloatSlider(description="τ", min=0.2, max=8, step=0.1, value=${tau}, continuous_update=False)
beta = FloatSlider(description="β", min=0.2, max=2, step=0.05, value=${beta}, continuous_update=False)`,
      values:'tau.value, beta.value'
    };
  }
  if (kind==='fit') {
    const {first,last,rows}=state;
    lineFit(rows,first,last);
    const start='('+first+', '+last+')';
    return {args:'window', start, values:'window.value',
      widgets:`window = IntRangeSlider(description="Rows", min=1, max=len(rows), value=${start}, continuous_update=False)`};
  }
  return {args:'', start:''};
}

export function pythonCell(kind, state, widget=false, suffix='example') {
  if (!Object.hasOwn(artists,kind) || !/^[a-z0-9]{1,16}$/.test(suffix) ||
      !['color','monochrome'].includes(state.mode) || (widget && !recipes[kind].interactive))
    throw Error('Invalid template selection.');
  const recipe=recipes[kind], values=controls(kind,state), name='_wb_plot_'+suffix;
  let input='';
  if (recipe.columns) {
    // Revalidate at the code boundary, including callers other than the form.
    const rows=parseRows(kind,asText(state.rows));
    input=`    # ${recipe.columns} · ${state.sample?'illustrative values':'pasted values'}\n    rows = np.array([\n`+
      rows.map(row=>'        '+JSON.stringify(row)+',').join('\n')+'\n    ], dtype=float)\n';
  }
  // Match the plot owner's Notebook canvas. Use the shared style_context
  // API across plotting editions. A standalone PNG keeps the selected state.
  const draw=`with style_context(color_mode=mode, overrides={"labelsize": 12, "tick_labelsize": 10, "legend.fontsize": 10}):
    fig = Figure(figsize=(6.4, ${kind==='panels'?'5':'4'}), dpi=100, layout="constrained")
    ax = fig.subplots(${kind==='panels'?'2, 1, sharex=True, gridspec_kw={"hspace": 0}':''})
${indent(artists[kind],4)}
    with BytesIO() as data:
        FigureCanvasAgg(fig).print_png(data)
        image = {"image/png": b64encode(data.getvalue()).decode("ascii"), "text/plain": caption}
        ${widget?'return image':'display(image, raw=True)'}`;
  const action=widget ? `def render(${values.args}):
${indent(draw,4)}

from ipywidgets import ${kind==='fit'?'IntRangeSlider':'FloatSlider'}, VBox
${values.widgets}
controls = VBox([${values.args}])
display(controls, exclude=["text/plain"])
picture = display(render(${values.values}), raw=True, display_id=True)

def redraw(change):
    picture.update(render(${values.values}), raw=True)

for slider in controls.children:
    slider.observe(redraw, names="value")` : (values.args ? values.args+' = '+values.start+'\n' : '')+draw;
  return `# ${recipe.title} · wb-plot-styles${widget?' · save after moving the controls to keep the current PNG':''}
def ${name}():
    import numpy as np
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from IPython.display import display
    from base64 import b64encode
    from io import BytesIO
    from wb_plot_styles import style_context

    mode = "${state.mode}"
${input}
${indent(action,4)}

${name}()
del ${name}`;
}
