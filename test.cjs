"use strict";
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),path=require("node:path");
const html=fs.readFileSync(path.join(__dirname,"index.html"),"utf8");
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(script); // Syntaxprüfung des gesamten Browser-Scripts.
const src=script.split(";const e=engine(),")[0];
const e=vm.runInNewContext(src+";engine()");
let passed=0;
function eq(a,b){assert.equal(JSON.stringify(a),JSON.stringify(b));passed++}
function rejects(fn){assert.throws(fn);passed++}
eq(e.dtc(0x03,0x01),"P0301");eq(e.dtc(0xc1,0x23),"U0123");eq(e.dtc(0x52,0xab),"C12AB");eq(e.ecn("ECN 030101").code,"P0301");eq(e.ecn("000000").code,null);rejects(()=>e.ecn("0301"));eq(e.vin("1M8GDM9AXKP042788").checkMatches,true);eq(e.vin("W0L00000000000000").wmi,"W0L");rejects(()=>e.vin("WOL00000000000000"));eq(e.payload(e.bytes("41 0C 1A F8")).value,1726);eq(e.payload(e.bytes("41 05 7B")).value,83);eq(e.payload(e.bytes("41 42 36 B0")).value,14);eq(e.payload(e.bytes("43 02 03 01 C1 23")).codes.map(c=>c.code),["P0301","U0123"]);eq(e.payload(e.bytes("43 00")).codes,[]);rejects(()=>e.payload(e.bytes("43 02 03 01")));eq(e.payload(e.bytes("43 03 01"),"legacy").codes[0].code,"P0301");eq(e.payload(e.bytes("59 02 FF 12 34 56 09")).records[0].flags,["Test fehlgeschlagen","Confirmed DTC"]);eq(e.log("can0 7E8#04410C1AF8000000\ncan0 123#0102").rows[0].value,1726);eq(e.log("can0 7E8#100A430403010302\ncan0 7E8#2103030304000000").rows[0].codes.length,4);eq(e.log("can0 7E8#100A430403010302\ncan0 7E8#2203030304000000").errors.length,1);eq(e.log("can0 7E8#100A430403010302").errors.length,1);eq(e.binary(new Uint8Array([0,255,0,255])).entropy,1);eq(e.compare([1,2,3],[1,4,3,5]).changed,2);eq(e.compare([1,2,3],[1,4,3,5]).regions,2);eq(e.dump(new Uint8Array([65,0]),0).endsWith("A."),true);rejects(()=>e.bytes("123"));rejects(()=>e.payload(e.bytes("41 0C 1A")));eq(e.log("(1.2) can0 18DAF110#03410D3C00000000").rows[0].value,60);
console.log(passed+" assertions passed; browser script syntax OK");