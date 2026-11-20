import type {LocatedPoint} from './dashboard-data';
export type AssistantContext={target:string;region:string;district:string;point?:LocatedPoint;guideOnly?:boolean};
export type AssistantRequest=AssistantContext & {id:number};
