import test from 'node:test';
import assert from 'node:assert/strict';
import {
  detectDeviceTier,
  fingerprintBytes,
  resolveDeviceQualityProfile,
} from './deviceProfile';
import { LandmarkRegistry } from './landmarkRegistry';

test('auto-detects desktop, tablet, and mobile devices before loading any GLB', () => {
  // Desktop Chrome on 1920x1080
  const desktop = resolveDeviceQualityProfile({
    userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36',
    viewportWidth: 1920,
    viewportHeight: 1080,
    coarsePointer: false,
    maxTouchPoints: 0,
    deviceMemoryGb: 16,
    isSoftwareGl: false,
  });
  assert.equal(desktop.tier, 'desktop');
  assert.equal(desktop.shadowMapSize, 2048);
  assert.equal(desktop.maxConcurrentGlbs, Number.POSITIVE_INFINITY);
  assert.equal(desktop.antialias, true);

  // iPadOS Safari (Macintosh UA + multi-touch)
  const ipad = resolveDeviceQualityProfile({
    userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15',
    viewportWidth: 1024,
    viewportHeight: 768,
    coarsePointer: true,
    maxTouchPoints: 5,
    isSoftwareGl: false,
  });
  assert.equal(ipad.tier, 'tablet');
  assert.equal(ipad.shadowMapSize, 1024);
  assert.equal(ipad.maxConcurrentGlbs, 4);

  // iPhone Safari
  const iphone = resolveDeviceQualityProfile({
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1',
    viewportWidth: 390,
    viewportHeight: 844,
    coarsePointer: true,
    maxTouchPoints: 5,
    isSoftwareGl: false,
  });
  assert.equal(iphone.tier, 'mobile');
  assert.equal(iphone.enableShadows, false);
  assert.equal(iphone.maxConcurrentGlbs, 2);
  assert.equal(iphone.pbrTextureSize, 128);

  // Low-RAM 4GB laptop safely steps down to tablet tier
  assert.equal(
    detectDeviceTier({
      userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128.0.0.0',
      viewportWidth: 1366,
      viewportHeight: 768,
      coarsePointer: false,
      maxTouchPoints: 0,
      deviceMemoryGb: 4,
      isSoftwareGl: false,
    }),
    'tablet'
  );
});

test('fingerprintBytes uniquely identifies identical vs distinct embedded GLB image blobs', () => {
  const a = new Uint8Array([10, 20, 30, 40, 50, 60, 70, 80]);
  const b = new Uint8Array([10, 20, 30, 40, 50, 60, 70, 80]);
  const c = new Uint8Array([10, 20, 30, 41, 50, 60, 70, 80]);
  assert.equal(fingerprintBytes(a), fingerprintBytes(b));
  assert.notEqual(fingerprintBytes(a), fingerprintBytes(c));
});

test('LandmarkRegistry initializes all 36 landmarks and disposes cleanly without throwing', () => {
  const reg = new LandmarkRegistry();
  assert.equal(reg.getCount(), 36);
  assert.deepEqual(reg.getTextureDedupStats(), { uniquePooled: 0, dedupHits: 0 });
  reg.dispose();
  assert.equal(reg.getLoadedGlbIds().length, 0);
});
