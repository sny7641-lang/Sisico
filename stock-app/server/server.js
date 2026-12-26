// 사무실 PC용 시세 중계 서버. 지금은 연습 데이터만 보낸다(키움 연결은 API 발급 후 추가).
const http = require('http');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const Demo = require('../www/demo.js');

const PORT = Number(process.env.PORT || 8787);
const file = path.join(__dirname, 'token.txt');
if (!fs.existsSync(file)) fs.writeFileSync(file, crypto.randomBytes(9).toString('hex'));
const token = fs.readFileSync(file, 'utf8').trim();
const feed = Demo.create();

http.createServer((req, res) => {
  const send = (code, body) => {
    res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'x-token' });
    res.end(JSON.stringify(body));
  };
  if (req.method === 'OPTIONS') return send(204, {});
  if (req.headers['x-token'] !== token) return send(401, { error: '접속키가 다릅니다' });
  if (req.url === '/snapshot') return send(200, feed.snapshot());
  send(404, { error: '없는 주소' });
}).listen(PORT, () => {
  console.log(`서버 실행 중: 포트 ${PORT}`);
  console.log(`앱 설정에 넣을 접속키: ${token}`);
});
