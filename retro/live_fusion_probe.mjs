// 对私有协议测试账号进行真实网关/NPC合成验收，报告不包含密码或票据。
import { readFile, writeFile } from 'node:fs/promises';
const root = new URL('../web-client/.runtime/', import.meta.url);
const credentials = JSON.parse(await readFile(new URL('probe-account.json', root), 'utf8'));
const character = `Mir${credentials.account.slice(1)}`;
const report = { successPercent: 10, failureConsumes: 3, attempts: [], entered: false };
const socket = new WebSocket('ws://127.0.0.1:18800/ws');
const queue = [];
let waiter;
const inventory = new Map();
const entities = new Map();
let mapGeneration = 0;
let player;
socket.addEventListener('message', event => {
  const envelope = JSON.parse(event.data);
  mapGeneration = envelope.mapGeneration;
  const message = envelope.message;
  if (message.type === 'entity' && message.self) player = message;
  if (message.type === 'inventory') { inventory.clear(); for (const item of message.items) inventory.set(item.makeIndex, item); }
  if (message.type === 'itemAdded') inventory.set(message.item.makeIndex, message.item);
  if (message.type === 'itemRemoved') inventory.delete(message.makeIndex);
  if (message.type === 'entity') entities.set(message.id, { ...entities.get(message.id), ...message });
  if (waiter) { const current = waiter; waiter = undefined; current(message); } else queue.push(message);
});
async function receive() {
  if (queue.length) return queue.shift();
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { waiter = undefined; reject(new Error('Gateway timed out')); }, 15000);
    waiter = message => { clearTimeout(timer); resolve(message); };
  });
}
async function until(predicate) {
  const deadline = Date.now() + 20000;
  const types = [];
  for (let count = 0; count < 2000; count++) {
    const message = await receive();
    types.push(message.type);
    if (message.type === 'error') throw new Error(`Gateway rejected command: ${message.message ?? message.error}`);
    if (predicate(message)) return message;
    if (Date.now() > deadline) throw new Error(`Event deadline exceeded; last types: ${types.slice(-12).join(',')}`);
  }
  throw new Error('Expected event not received');
}
const send = command => socket.send(JSON.stringify(command));
const count = name => [...inventory.values()].filter(item => item.name === name).length;
try {
  await until(message => message.type === 'connected');
  send({ type: 'login', account: credentials.account, password: credentials.password });
  await until(message => message.type === 'characters');
  send({ type: 'selectCharacter', name: character });
  await until(message => message.type === 'entity' && message.self);
  report.entered = true;
  await until(message => message.type === 'entity' && message.name === '战士合成师' && message.x === 290);
  const npc = [...entities.values()].find(entity => entity.name === '战士合成师' && entity.x === 290);
  report.position = [player.x, player.y];
  console.log('Fixture position', player.x, player.y, 'NPC', npc.x, npc.y);
  const offsets = [[0,-1],[1,-1],[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1]];
  await new Promise(resolve=>setTimeout(resolve,1200));
  let actionId=0;
  for (const direction of [7,0,1,6,2]) {
    if (Math.max(Math.abs(player.x-npc.x), Math.abs(player.y-npc.y))<=1) break;
    const [dx,dy]=offsets[direction];
    send({type:'move',actionId:++actionId,mapGeneration,x:player.x+dx,y:player.y+dy,direction,run:false});
    const result=await until(message=>message.type==='actionResult' && message.actionId===actionId);
    console.log('Approach',JSON.stringify(result));
    if (result.accepted) player = {...player,x:result.x,y:result.y};
    await new Promise(resolve=>setTimeout(resolve,850));
  }
  send({ type: 'inventory' });
  await until(message => message.type === 'inventory');
  report.materialsBefore = count('雷霆项链');
  console.log('Entered fixture with materials',report.materialsBefore);
  if (process.argv.includes('--verify-save')) {
    const previous=JSON.parse(await readFile(new URL('reports/live-fusion.json',root),'utf8'));
    if (count('雷霆项链')!==previous.materialsAfter || count('雷霆项链+1')!==previous.productsAfter)
      throw new Error('Reconnected inventory does not match the saved fusion outcome');
    report.reconnectedInventoryVerified=true;
    console.log('PASS reconnect: materials and products persisted');
  } else {
  if (report.materialsBefore < 3) throw new Error('Isolated test materials are missing');
  send({ type: 'npc', targetId: npc.id });
  const dialogue = await until(message => message.type === 'npcDialogue');
  console.log('Opened fusion NPC');
  if (!dialogue.text.includes('10%') || !dialogue.text.includes('失败消耗三件')) throw new Error('NPC probability text mismatch');
  for (let attempt = 0; attempt < 13 && count('雷霆项链') >= 3; attempt++) {
    await new Promise(resolve=>setTimeout(resolve,1100));
    const before = count('雷霆项链');
    const productsBefore = count('雷霆项链+1');
    send({ type: 'dialogueSelect', npcId: npc.id, command: '@item4' });
    await until(message => message.type === 'npcDialogue');
    console.log('Selected necklace recipe');
    send({ type: 'dialogueSelect', npcId: npc.id, command: '@fuse_4_0_confirm' });
    const confirm = await until(message => message.type === 'npcDialogue');
    console.log('Received 10% confirmation');
    if (!confirm.text.includes('10%')) throw new Error('Confirmation probability mismatch');
    send({ type: 'dialogueSelect', npcId: npc.id, command: '@fuse_4_0' });
    const outcome = await until(message => typeof message.text === 'string' && /合成成功|合成失败/.test(message.text));
    console.log('Received fusion outcome',outcome.type);
    // 扣发事件先于结果提示到达；避免触发服务端30秒背包查询节流。
    const succeeded = outcome.text.includes('合成成功');
    const after = count('雷霆项链');
    const productsAfter = count('雷霆项链+1');
    if (before - after !== 3 || productsAfter - productsBefore !== (succeeded ? 1 : 0))
      throw new Error('Server inventory changes do not match the displayed outcome');
    report.attempts.push({ succeeded, consumed: before - after, productsAdded: productsAfter - productsBefore });
    console.log(`PASS attempt ${attempt + 1}: ${succeeded ? 'success' : 'failure'}, consumed 3, products +${productsAfter - productsBefore}`);
  }
  report.materialsAfter = count('雷霆项链');
  report.productsAfter = count('雷霆项链+1');
  report.observedSuccess = report.attempts.some(attempt => attempt.succeeded);
  report.observedFailure = report.attempts.some(attempt => !attempt.succeeded);
  if (!report.observedFailure) throw new Error('Failure branch was not observed');
  }
} catch (error) {
  report.error = error.message; process.exitCode = 1; console.error(error.message);
} finally {
  socket.close();
  await writeFile(new URL(process.argv.includes('--verify-save')?'reports/live-fusion-reconnect.json':'reports/live-fusion.json', root), JSON.stringify(report, null, 2));
}
