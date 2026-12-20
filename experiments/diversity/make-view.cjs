'use strict';
// A portable HTML report. Inputs are the offline matrix, never read from a save.
const fs=require('node:fs'),path=require('node:path');
const {transform,assess}=require('../../lab/diversity.cjs');
const data=require('./choices.json');
const report=fs.readFileSync(path.join(__dirname,'view.template'),'utf8');
const snapshot={...data,scenarios:data.scenarios.map(({year,env,input})=>({year,env,input}))};
process.stdout.write(report.replace('__INPUT__',JSON.stringify(snapshot).replaceAll('<','\\u003c'))
  .replace('__MATH__',transform.toString()+'\n'+assess.toString()));
