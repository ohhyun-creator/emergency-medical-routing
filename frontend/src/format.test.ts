import {it,expect} from 'vitest';
import {countText} from './format';
it('보고값 0과 누락을 구분한다',()=>{
 expect(countText({effective_value:0,information_status:'reported'})).toBe('0');
 expect(countText({effective_value:null,information_status:'unknown',value:0})).toBe('미확인');
 expect(countText(undefined)).toBe('미확인');
});
