// Exercise real map-view code with delayed chunk delivery and a deterministic camera clock.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import ts from 'typescript';
import {fileURLToPath} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const source=fs.readFileSync(process.env.MAP_MOVEMENT_SOURCE??path.join(root,'apps/web/src/map-view.ts'),'utf8');
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const deferred=()=>{let resolve;const promise=new Promise(done=>{resolve=done;});return {promise,resolve};};

async function scene(){
 let time=0,blocked=false;
 const fetchStarted=deferred(),fetchReleased=deferred(),writes=[];
 class Container{
  children=[];x=0;y=0;destroyed=false;
  position={set:(x,y)=>{this.x=x;this.y=y;}};
  addChild(...children){this.children.push(...children);return children[0];}
  addChildAt(child,index){this.children.splice(index,0,child);}
  removeChild(child){this.children=this.children.filter(value=>value!==child);}
  removeChildren(){return this.children.splice(0);}
  destroy(){this.destroyed=true;}
 }
 class Graphics extends Container{
  rect(){return this;}fill(){return this;}roundRect(){return this;}stroke(){return this;}
  moveTo(){return this;}lineTo(){return this;}
 }
 class Application{
  stage=new Container();screen={width:800,height:600};canvas={};callbacks=[];
  ticker={add:fn=>this.callbacks.push(fn)};
  async init(options){this.options=options;this.stage.position.set=(x,y)=>{this.stage.x=x;this.stage.y=y;writes.push({x,y});};}
 }
 const world={width:800,height:800,chunks:[]};
 for(let x=0;x<800;x+=20)for(let y=0;y<800;y+=20)world.chunks.push({x,y,width:20,height:20,file:`${x}-${y}.bin`});
 const context={exports:{},performance:{now:()=>time},require:name=>name==='pixi.js'
  ?{Application,Container,Graphics,Sprite:Container,Texture:{EMPTY:{}},Assets:{load:async()=>({source:{}})}}
  :{FrameBudget:class{attach(){}}},fetch:async url=>{
   if(url.endsWith('map.json'))return {ok:true,json:async()=>world};
   if(url.endsWith('library.json'))return {ok:true,json:async()=>({frames:{},empty:[],missing:[]})};
   if(blocked){fetchStarted.resolve();await fetchReleased.promise;}
   return {ok:true,arrayBuffer:async()=>new ArrayBuffer(20*20*12)};
  }};
 vm.createContext(context);vm.runInContext(compiled,context);
 const status={textContent:''},view=await context.exports.createMapView({appendChild(){}},status);
 return {view,status,writes,delayChunks(){blocked=true;},fetchStarted,release(){blocked=false;fetchReleased.resolve();},
  tick(next){time=next;for(const fn of view.app.callbacks)fn();}};
}

const delayed=await scene();
assert.equal(delayed.view.app.options.preserveDrawingBuffer,true,
 'The browser can composite a cleared WebGL back buffer between frames');
delayed.delayChunks();
delayed.view.moveCenter(316,624,600,0);
await delayed.fetchStarted.promise;
delayed.tick(600);
delayed.view.moveCenter(317,624,600,600);
delayed.tick(1200);
delayed.writes.length=0;
delayed.release();
await delayed.view.setCollision(false);
assert.ok(delayed.writes.every(point=>point.x===400-317*48&&point.y===300-624*32),
 'An old map render pulled the finished camera back to an earlier movement target');
assert.equal(delayed.view.app.stage.x,400-317*48);
console.log('PASS delayed map loading cannot reset a newer completed camera movement');

const coverage=await scene();
coverage.view.moveCenter(300,624,600,0);
for(let turn=0;turn<30;turn++)await Promise.resolve();
assert.ok(coverage.status.textContent.includes('300, 624'),
 'Map loading started too late to cover the moving 800x600 viewport');
console.log('PASS horizontal walking requests map coverage before the visible edge is reached');
