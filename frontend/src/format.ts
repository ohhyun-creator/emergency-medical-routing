import type {Item} from './types';
export const countText=(item?:Item):string=>item?.information_status==='reported' && item.effective_value!=null ? String(item.effective_value) : '미확인';
export const timeText=(value?:string|null):string=>value ? new Date(value).toLocaleString('ko-KR',{timeZone:'Asia/Seoul',hour12:false})+' KST' : '미확인';
export const stopText:Record<string,string>={target_reached:'추천 목표 도달',radius_limit:'최대 검색 반경 도달',candidate_limit:'후보 상한 도달',medical_request_limit:'의료정보 요청 한도',eta_request_limit:'ETA 요청 한도'};
export const resourceKeys=['emergency_beds','icu_beds','general_inpatient_beds','operating_rooms'] as const;
export const resourceLabels=['응급실','일반 ICU','일반 입원실','수술실'];
