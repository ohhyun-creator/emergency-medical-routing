// Synthetic examples only. Never supply phone numbers or usable navigation coordinates.
const base={type:'시연용 기관',address:null,phone:null,mainPhone:null,lat:null,lon:null,er:null,standard:null,icu:null,or:null,updated:null};
const hospitals=[{...base,id:'DEMO0001',name:'[시연] 가상 응급의료기관',departments:['내과','이비인후과']},{...base,id:'DEMO0002',name:'[시연] 가상 의원',departments:['내과']}];
function facility(kind){return {id:kind==='aed'?'DEMOAED1':'DEMOPHA1',name:kind==='aed'?'[시연] 가상 AED':'[시연] 가상 약국',address:base.address,phone:null,lat:null,lon:null,place:null,model:null,note:'실제 시설이 아닙니다.',hours:['월요일','화요일','수요일','목요일','금요일','토요일','일요일','공휴일'].map(day=>({day,start:null,end:null})),today:null,sunday:null};}
export function demoResponse(request){
 const u=new URL(request.url),p=u.searchParams;const checked=new Date().toISOString();
 if(request.method!=='GET')return Response.json({error:'GET만 지원합니다.'},{status:405});
 const region=p.get('region')||'all',district=p.get('district')||'';
 if((region!=='all'&&!/^[가-힣]{2,16}$/.test(region))||district.length>35||(region==='all'&&district))return Response.json({error:'지역을 확인하세요.'},{status:400});
 if(p.has('lat')||p.has('lon'))return Response.json({error:'시연 모드에서는 GPS 검색을 제공하지 않습니다. 서울특별시 종로구를 선택하세요.'},{status:400});
 const page=Number(p.get('page')??1);if(!Number.isInteger(page)||page<1||page>10000)return Response.json({error:'페이지를 확인하세요.'},{status:400});
 const visible=(region==='all'||region==='서울특별시')&&(!district||district==='종로구');
 if(u.pathname==='/api/hospitals'){
  if(p.get('mode')==='detail'){const h=hospitals.find(x=>x.id===p.get('hpid'));return h?Response.json({departments:h.departments,procedures:[],checked}):Response.json({error:'시연 기관을 찾지 못했습니다.'},{status:404});}
  const dept=p.get('specialty');const labels={D001:'내과',D013:'이비인후과'};
  const rows=visible?hospitals.filter(x=>(!dept||x.departments.includes(labels[dept]))&&(!p.get('keyword')||x.name.includes(p.get('keyword')))):[];
  return Response.json({hospitals:page===1?rows:[],total:rows.length,checked,partial:false});
 }
 const kind=p.get('kind');if(!['aed','pharmacy'].includes(kind))return Response.json({error:'시설 종류를 확인하세요.'},{status:400});
 const f=facility(kind);
 if(p.get('detail')==='1')return kind==='pharmacy'&&p.get('hpid')===f.id?Response.json({facility:f,checked}):Response.json({error:'시연 약국을 찾지 못했습니다.'},{status:404});
 return Response.json({facilities:visible&&page===1?[f]:[],total:visible?1:0,page,pageSize:20,partial:false,nearby:false,checked});
}
