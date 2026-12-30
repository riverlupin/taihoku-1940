import test from 'node:test';
import assert from 'node:assert/strict';
import {
  computeDualStickIntent,
  computeJoystickZoneLayout,
  fovToZoomFactor,
} from './explorerControls';

test('left stick maps UP=forward, DOWN=backward, LEFT=ascend, RIGHT=descend', () => {
  const fwd = computeDualStickIntent({
    leftActive: true,
    leftX: 0,
    leftY: 1,
    rightActive: false,
    rightX: 0,
    rightY: 0,
  });
  assert.equal(fwd.forward, 1);
  assert.equal(fwd.vertical, 0);
  assert.equal(fwd.zoomActive, false);

  const back = computeDualStickIntent({
    leftActive: true,
    leftX: 0,
    leftY: -1,
    rightActive: false,
    rightX: 0,
    rightY: 0,
  });
  assert.equal(back.forward, -1);

  const ascend = computeDualStickIntent({
    leftActive: true,
    leftX: -1,
    leftY: 0,
    rightActive: false,
    rightX: 0,
    rightY: 0,
  });
  assert.equal(ascend.vertical, 1);
  assert.equal(ascend.forward, 0);

  const descend = computeDualStickIntent({
    leftActive: true,
    leftX: 1,
    leftY: 0,
    rightActive: false,
    rightX: 0,
    rightY: 0,
  });
  assert.equal(descend.vertical, -1);
});

test('right stick maps UP=look up, DOWN=look down, LEFT=turn left, RIGHT=turn right', () => {
  const lookUp = computeDualStickIntent({
    leftActive: false,
    leftX: 0,
    leftY: 0,
    rightActive: true,
    rightX: 0,
    rightY: 1,
  });
  assert.equal(lookUp.pitch, 1);
  assert.equal(lookUp.yaw, 0);

  const turnLeft = computeDualStickIntent({
    leftActive: false,
    leftX: 0,
    leftY: 0,
    rightActive: true,
    rightX: -1,
    rightY: 0,
  });
  assert.equal(turnLeft.yaw, 1);
  assert.equal(turnLeft.pitch, 0);

  const turnRight = computeDualStickIntent({
    leftActive: false,
    leftX: 0,
    leftY: 0,
    rightActive: true,
    rightX: 1,
    rightY: 0,
  });
  assert.equal(turnRight.yaw, -1);
});

test('spreading both circles outward zooms in and pinching inward zooms out without interfering with walk+turn', () => {
  const spreadZoomIn = computeDualStickIntent({
    leftActive: true,
    leftX: -0.85,
    leftY: 0.05,
    rightActive: true,
    rightX: 0.85,
    rightY: -0.05,
  });
  assert.equal(spreadZoomIn.zoomActive, true);
  assert.ok(spreadZoomIn.zoomRate > 0.5);
  assert.equal(spreadZoomIn.vertical, 0);
  assert.equal(spreadZoomIn.yaw, 0);

  const pinchZoomOut = computeDualStickIntent({
    leftActive: true,
    leftX: 0.85,
    leftY: 0,
    rightActive: true,
    rightX: -0.85,
    rightY: 0,
  });
  assert.equal(pinchZoomOut.zoomActive, true);
  assert.ok(pinchZoomOut.zoomRate < -0.5);

  // Walking forward while turning right must remain independent dual-stick flight, NOT zoom!
  const walkAndTurn = computeDualStickIntent({
    leftActive: true,
    leftX: 0.05,
    leftY: 0.9,
    rightActive: true,
    rightX: 0.8,
    rightY: 0,
  });
  assert.equal(walkAndTurn.zoomActive, false);
  assert.ok(walkAndTurn.forward > 0.7);
  assert.ok(walkAndTurn.yaw < -0.6);
});

test('ergonomic joystick zones hug bezels on tablet and sit comfortably inset on landscape phones', () => {
  const phone = computeJoystickZoneLayout(844, 390, 'mobile');
  assert.equal(phone.formFactor, 'phone');
  assert.ok(phone.leftCenter.x > 100 && phone.leftCenter.x < 160);

  const tablet = computeJoystickZoneLayout(1180, 820, 'tablet');
  assert.equal(tablet.formFactor, 'tablet');
  // Tablet sticks stay closer to the left/right frames proportionally (< 9% of width)
  assert.ok(tablet.leftCenter.x / 1180 < 0.09);
  assert.ok((1180 - tablet.rightCenter.x) / 1180 < 0.09);
  assert.equal(fovToZoomFactor(45), 1);
  assert.ok(fovToZoomFactor(22.5) === 2);
});
