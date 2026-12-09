import test from 'node:test';
import assert from 'node:assert/strict';
import { introPose, dashboardPose } from '../src/cinematics.js';

test('opening pulls away from the core, then scrolling zooms out and back in', () => {
  const macro = introPose({ arrival: 0 });
  const reveal = introPose({ arrival: 1 });
  const orbit = introPose({ progress: 0.48 });
  const approach = introPose({ progress: 0.95 });
  assert.ok(reveal.distance > macro.distance + 5, 'Automatic arrival is a visible zoom-out');
  assert.ok(orbit.distance > reveal.distance + 4, 'Orbit chapter widens the view');
  assert.ok(approach.distance < orbit.distance - 7, 'Approach chapter zooms in');
  assert.ok(orbit.spread > reveal.spread, 'The floating geometry opens into a wider field');
});

test('entry flight anticipates, passes through the portal, and keeps camera values finite', () => {
  const start = introPose({ progress: 0.83 });
  const anticipation = introPose({ progress: 0.83, exit: 0.15 });
  const finish = introPose({ progress: 0.83, exit: 1 });
  assert.ok(anticipation.distance > start.distance, 'Small pullback before the flight');
  assert.ok(finish.distance < -5, 'Camera travels through the central plane into the tunnel');
  assert.ok(finish.fov > start.fov + 20, 'Perspective expands during the flight');
  for (let i = 0; i <= 100; i++) {
    for (const narrow of [true, false]) {
      const pose = introPose({ progress: i / 100, exit: i / 100, arrival: i / 100, narrow });
      assert.ok(Object.values(pose).every(Number.isFinite));
      assert.ok(pose.fov > 20 && pose.fov < 85);
      assert.ok(pose.flash >= 0 && pose.flash <= 1);
    }
  }
});

test('low-motion mode removes all camera, zoom, and flight movement', () => {
  const still = introPose({ reduced: true });
  assert.deepEqual(introPose({ progress: 1, arrival: 0, exit: 1, reduced: true }), still);
  assert.deepEqual(dashboardPose(1, true), dashboardPose(0, true));
  assert.equal(still.travel, 0);
  assert.equal(still.flash, 0);
});

test('dashboard scrolling changes camera depth and reverses without accumulating drift', () => {
  const top = dashboardPose(0);
  const lower = dashboardPose(1);
  assert.ok(lower.distance < top.distance - 2, 'Hero zooms in as it scrolls away');
  assert.ok(lower.rotationY > top.rotationY + 1, 'Hero rotates in three dimensions');
  assert.deepEqual(dashboardPose(-1), top, 'Scrolling back restores the starting camera');
  assert.deepEqual(dashboardPose(2), lower, 'Camera travel stays within its bounds');
});
