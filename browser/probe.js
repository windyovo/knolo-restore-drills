// A center-point observation, not a browser actionability implementation.
// Pass to page.evaluate(probeCenter, selector), or use directly in a DOM.
function probeCenter(selector) {
 const node=document.querySelector(selector);
 if(!node) return {kind:'absent'};
 if(node.matches(':disabled,[aria-disabled="true"]')) return {kind:'disabled'};
 const r=node.getBoundingClientRect(), x=Math.floor(r.left+r.width/2), y=Math.floor(r.top+r.height/2);
 if (!r.width || !r.height || x<0 || y<0 || x>=innerWidth || y>=innerHeight) return {kind:'not-sampled'};
 const hit=document.elementFromPoint(x,y);
 return {kind:hit && (node===hit || node.contains(hit))?'reachable':'intercepted',
   point:[x,y], hit:hit?(hit.id?'#'+hit.id:hit.tagName.toLowerCase()):null,
   relation:!hit?'none':hit===node?'self':node.contains(hit)?'descendant':'other'};
}
if (typeof module!=='undefined') module.exports={probeCenter};
