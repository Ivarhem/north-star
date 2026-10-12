// Small DOM contract harness, not a layout engine or browser accessibility audit.
import vm from 'node:vm';
export function renderHTML(html, override) {
  class Node {
    constructor(tag,document){this.tagName=tag;this.document=document;this.children=[];this.attributes={};this.listeners={};this._text='';this.className='';this.parentNode=null;}
    set textContent(value){this.children=[];this._text=String(value);}
    get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
    set innerHTML(_){throw new Error('Unsafe innerHTML insertion');}
    append(...nodes){for(let n of nodes){if(typeof n==='string')n=this.document.createTextNode(n);n.parentNode=this;this.children.push(n);}}
    replaceChildren(...nodes){this.children=[];this._text='';this.append(...nodes);}
    setAttribute(k,v){this.attributes[k]=String(v);}
    getAttribute(k){return this.attributes[k]??null;}
    addEventListener(k,f){(this.listeners[k]??=[]).push(f);}
    dispatch(k){for(const fn of this.listeners[k]||[])fn({target:this});}
    click(){this.dispatch('click');}
    focus(){this.document.activeElement=this;}
    scrollIntoView(){this.document.scrolledTo=this.id;}
  }
  const document={
    activeElement:null,
    createElement(tag){return new Node(tag,this);},
    createTextNode(text){const n=new Node('#text',this);n.textContent=text;return n;},
    getElementById(id){return all(this.root).find(n=>n.id===id)||null;}
  };
  document.root=document.createElement('body');
  const app=document.createElement('div');app.id='app';
  const data=document.createElement('script');data.id='dataset';
  const payload=override||JSON.parse(html.match(/id="dataset">([\s\S]*?)<\/script>/)[1]);
  data.textContent=JSON.stringify(payload);document.root.append(app,data);
  const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const context={document,location:{hash:''},URL,Date,structuredClone,console};
  vm.runInNewContext(script,context,{timeout:2000});
  return {document,app,payload,context,all:()=>all(app)};
}
export function all(node){return [node,...node.children.flatMap(all)];}

