import test from 'node:test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { createRoadguardServer } from '../server/index.mjs';
import { FixedSegmentMatcher } from '../adapter/gps-route-matcher';

const now = 1_800_000_000_000;
const reader = 'reader-camera-api-0123456789-abcdefghijklmnopqrstuvwxyz';
const source = 'source-camera-api-0123456789-abcdefghijklmnopqrstuvwxyz';
const headers = (token: string) => ({ Authorization: `Bearer ${token}`, 'Content-Type': 'application/x-ndjson' });

test('authenticated NDJSON camera ingestion converts GPS through matcher and exposes safe metrics', async t => {
  const server = createRoadguardServer({ credentials: [{ role: 'reader', token: reader }, { role: 'source', token: source, sourceId: 'camera-one', sourceType: 'dashcam' }], now: () => now, cameraMatcher: new FixedSegmentMatcher({ segmentId: 'main-east', lengthM: 1200 }) });
  server.listen(0, '127.0.0.1'); await once(server, 'listening'); t.after(() => server.shutdown());
  const port = (server.address() as { port: number }).port; const base = `http://127.0.0.1:${port}`;
  const envelope = { version: 1, deviceId: 'vehicle-one', sourceId: 'camera-one', sourceType: 'dashcam', captureTime: now, receiveTime: now, frameId: 'frame-1', hazardType: 'animal_on_road', lighting: 'night', confidence: .95, clearView: true, gps: { lat: 0, lon: 200 / 111320, accuracyM: 4, headingDeg: 0, speedKph: 40, timestamp: now }, routeRef: { routeId: 'pilot-main', expectedDirection: 1 } };
  const first = await fetch(`${base}/integration/camera/observations`, { method: 'POST', headers: headers(source), body: JSON.stringify(envelope) + '\n' });
  assert.equal(first.status, 200); assert.equal((await first.json()).receipts[0].status, 'accepted');
  const replay = await fetch(`${base}/integration/camera/observations`, { method: 'POST', headers: headers(source), body: JSON.stringify(envelope) + '\n' });
  assert.equal((await replay.json()).receipts[0].status, 'replayed');
  const hazards = await fetch(`${base}/api/hazards`, { headers: { Authorization: `Bearer ${reader}` } });
  const snapshot = await hazards.json(); assert.equal(snapshot.hazards.length, 1); assert.equal(snapshot.hazards[0].hazardType, 'animal_on_road');
  const metrics = await fetch(`${base}/api/metrics`, { headers: { Authorization: `Bearer ${reader}` } });
  const body = await metrics.json(); assert.equal(body.cameraRecords, 2); assert.equal(body.cameraAccepted, 1); assert.equal(body.roadSafetyValidated, false); assert.equal(JSON.stringify(body).includes(source), false);
});

test('camera ingestion fails closed when no route matcher is configured', async t => {
  const server = createRoadguardServer({ credentials: [{ role: 'source', token: source, sourceId: 'camera-one', sourceType: 'dashcam' }], now: () => now });
  server.listen(0, '127.0.0.1'); await once(server, 'listening'); t.after(() => server.shutdown());
  const response = await fetch(`http://127.0.0.1:${(server.address() as { port: number }).port}/integration/camera/observations`, { method: 'POST', headers: headers(source), body: '{}\n' });
  assert.equal(response.status, 503);
});

test('camera receipts survive restart and backup; conflicts and raw GPS never enter audit state', async t => {
  const { mkdtemp, rm } = await import('node:fs/promises');
  const { tmpdir } = await import('node:os');
  const path = await import('node:path');
  const { DatabaseSync } = await import('node:sqlite');
  const { backupDatabase } = await import('../server/backup.mjs');
  const directory = await mkdtemp(path.join(tmpdir(), 'roadguard-camera-ledger-'));
  const databasePath = path.join(directory, 'live.sqlite');
  const snapshotPath = path.join(directory, 'restored.sqlite');
  const credentials = [{ role: 'reader' as const, token: reader }, { role: 'source' as const, token: source, sourceId: 'camera-one', sourceType: 'dashcam' as const }];
  let time = now;
  let matcherCalls = 0;
  let matcherAvailable = true;
  const matcher = new FixedSegmentMatcher({ segmentId: 'main-east', lengthM: 1200 });
  const countingMatcher = { resolve: (...args: Parameters<typeof matcher.resolve>) => { matcherCalls++; if (!matcherAvailable) throw new Error("Synthetic matcher outage"); return matcher.resolve(...args); } };
  let server = createRoadguardServer({ databasePath, credentials, now: () => time, cameraMatcher: countingMatcher, maxReplayEntriesPerSource: 2 });
  const listen = async () => { server.listen(0, '127.0.0.1'); await once(server, 'listening'); return `http://127.0.0.1:${(server.address() as { port: number }).port}`; };
  let base = await listen();
  t.after(async () => { if (server.listening) await server.shutdown(); await rm(directory, { recursive: true, force: true }); });
  const call = async (...records: unknown[]) => {
    const response = await fetch(`${base}/integration/camera/observations`, { method: 'POST', headers: headers(source), body: records.map(r => JSON.stringify(r)).join('\n') + '\n' });
    assert.equal(response.status, 200);
    return (await response.json()).receipts;
  };
  const get = async (route: string, token = reader) => {
    const response = await fetch(base + route, { headers: { Authorization: `Bearer ${token}` } });
    return { status: response.status, body: await response.json() };
  };
  const frame = { version: 1, deviceId: 'synthetic-device', sourceId: 'camera-one', sourceType: 'dashcam', captureTime: now, receiveTime: now, frameId: 'accepted-id', hazardType: 'animal_on_road', lighting: 'night', confidence: .95, clearView: true, gps: { lat: 0, lon: 333 / 111320, accuracyM: 5, headingDeg: 0, speedKph: 20, timestamp: now }, routeRef: { routeId: 'synthetic-route', expectedDirection: 1 } };
  // An enrolled source may not read network-wide evidence or invoke another source's matcher.
  assert.equal((await get('/api/hazards', source)).status, 403);
  assert.equal((await call({ ...frame, sourceId: 'other-camera' }))[0].reason, 'source-identity-mismatch');
  assert.equal(matcherCalls, 0);
  matcherAvailable = false;
  assert.equal((await call(frame))[0].reason, "route-matcher-unavailable");
  assert.equal((await get("/api/hazards")).body.hazards.length, 0);
  matcherAvailable = true;
  const rejected = { ...frame, frameId: 'rejected-id', confidence: .1 };
  const receipts = await call(frame, rejected, frame);
  assert.equal(receipts[0].status, 'accepted');
  assert.equal(receipts[1].status, 'rejected');
  assert.equal(receipts[2].status, 'replayed');
  assert.equal(receipts[2].originalStatus, 'accepted');
  assert.equal((await call({ ...frame, gps: { ...frame.gps, lon: 0.004 } }))[0].reason, 'frame-id-payload-conflict');
  assert.equal((await call({ ...frame, frameId: 'new-id' }))[0].reason, 'replay-ledger-capacity-reached');
  const before = (await get('/api/hazards')).body;
  const events = (await get('/api/events')).body;
  assert.equal(before.hazards.length, 1);
  assert.equal(events.events.filter((ev: { type: string }) => ev.type === 'camera.observation').length, 2);

  // Backup while WAL is live; restore into a fresh server and test old receipts.
  await backupDatabase(databasePath, snapshotPath);
  await server.shutdown();
  const db = new DatabaseSync(snapshotPath, { readOnly: true });
  try {
    const rows = db.prepare('SELECT payload,receipt FROM replays').all();
    assert.equal(rows.length, 2);
    assert.ok(rows.every(row => /^camera-v1:sha256:[a-f0-9]{64}$/.test(String(row.payload))));
    assert.equal(JSON.stringify(rows).includes('synthetic-device'), false);
    assert.equal(JSON.stringify(rows).includes(String(frame.gps.lon)), false);
    assert.equal(JSON.stringify(events).includes('synthetic-device'), false);
    assert.equal(JSON.stringify(events).includes('\"gps\"'), false);
  } finally { db.close(); }
  time += 180_000; // old evidence expires; exact retry only acknowledges saved receipt
  server = createRoadguardServer({ databasePath: snapshotPath, credentials, now: () => time, cameraMatcher: countingMatcher, maxReplayEntriesPerSource: 2 });
  base = await listen();
  const callsBeforeReplay = matcherCalls;
  const retried = await call(rejected, frame);
  assert.equal(retried[0].status, 'replayed');
  assert.equal(retried[0].originalStatus, 'rejected');
  assert.equal(retried[0].ok, false);
  assert.equal(retried[1].originalStatus, 'accepted');
  assert.equal(matcherCalls, callsBeforeReplay);
  assert.deepEqual((await get('/api/hazards')).body, before);
  assert.deepEqual((await get('/api/events')).body, events);
  const response = await fetch(base + '/api/alerts', { method: 'POST', headers: { Authorization: `Bearer ${reader}`, 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'synthetic-driver', kind: 'car', speedKph: 20, route: [{ segmentId: 'main-east', direction: 1, lengthM: 1200 }], legIndex: 0, offsetM: 300 }) });
  const alerts = await response.json();
  assert.equal(alerts.alerts.length, 0); // expired, not road clear
  assert.equal(alerts.roadSafetyValidated, false);
  assert.equal(alerts.emergencyDispatch, false);
  assert.match(alerts.warning, /no alert does not establish a safe road/i);
});
