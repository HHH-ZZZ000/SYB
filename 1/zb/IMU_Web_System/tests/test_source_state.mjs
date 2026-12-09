import test from "node:test";
import assert from "node:assert/strict";
import { freshness, sourceState } from "../web/models/sourceState.js";

test("T08 / personal migration: the same observation expires as the clock advances", () => {
  const valid = {result:"success", observed_ms:1000};
  const source = {attempt:valid, valid, ttl_ms:10000, available:true};
  assert.deepEqual(freshness(1000,11000,10000), {ageMs:10000, freshness:"fresh"});
  assert.equal(sourceState(source,11000).current,true);
  assert.equal(sourceState(source,11001).current,false);
  assert.equal(sourceState(source,11001).freshness,"stale");
});
test("T02/T06/T09/T11: unknown and no fix cannot use the last position as current", () => {
  for (const time of [null,undefined,NaN,2001]) assert.equal(freshness(time,2000,1000).ageMs,null);
  const valid = {result:"success",observed_ms:1000};
  for (const attempt of [{result:"no_fix",observed_ms:1100},{result:"failed",observed_ms:1100},
                         {result:"success",observed_ms:null}]) {
    const s=sourceState({attempt,valid,ttl_ms:60000,available:true},1200);
    assert.equal(s.current,false);
    assert.equal(s.ageMs,200);
  }
  assert.equal(sourceState({available:false},1200).outcome,"missing");
  assert.equal(sourceState({available:true},1200).outcome,"not_attempted");
});
