import assert from 'node:assert/strict';
import {test} from 'node:test';
const {phonePresentation}=await import('../lib/phone.mjs').catch(error=>{if(error.code==='ERR_MODULE_NOT_FOUND')return {};throw error;});

test('phone ranges remain visible exactly as provided without creating an invented dial target',()=>{
  assert.deepEqual(phonePresentation?.('031-686-7271~3'),{text:'031-686-7271~3',href:null});
  assert.deepEqual(phonePresentation?.('031-574-9118~9'),{text:'031-574-9118~9',href:null});
});

test('ordinary phone numbers retain their original text and existing dial link',()=>{
  assert.deepEqual(phonePresentation?.('031-615-7500'),{text:'031-615-7500',href:'tel:0316157500'});
});

test('missing numbers produce no phone entry and arbitrary text produces no dial link',()=>{
  assert.equal(phonePresentation?.(null),null);
  assert.equal(phonePresentation?.(''),null);
  assert.deepEqual(phonePresentation?.('02-1234-5678 (내선 101)'),{text:'02-1234-5678 (내선 101)',href:null});
});
