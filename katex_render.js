// stdin: JSON array of [latex, display]; stdout: JSON array of MathML strings
const katex = require('katex');
let buf=''; process.stdin.on('data',d=>buf+=d).on('end',()=>{
  const items=JSON.parse(buf);
  const out=items.map(([tex,disp])=>{try{return katex.renderToString(tex,{output:'mathml',displayMode:disp,throwOnError:true})}catch(e){return 'ERR:'+e.message}});
  process.stdout.write(JSON.stringify(out));
});
