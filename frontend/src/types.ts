export interface LocationContext { source:'browser_geolocation'|'region'; accuracy_m?:number; position_age_seconds:number }
export interface Position {latitude:number; longitude:number; location_context?:LocationContext}
export interface Criteria {needs_icu:boolean; needs_general_inpatient:boolean; needs_surgery_resources:boolean; selected_procedures:string[];traffic_delay:boolean}
export interface Item {raw?:unknown; value?:number|null;effective_value?:number|null; information_status?:string; label?:string;effective_state?:string;message_raw?:unknown;unknown_reasons?:string[]}
export interface Timestamps {source_updated_at?:string|null;fetched_at?:string|null;source_freshness?:string;source_time_status?:string}
export interface Hospital {hospital_id:string;name:string;latitude:number;longitude:number;straight_distance_km:number;rank?:number;classification_label:string;
 medical_resources:{items:Record<string,Item>;timestamps:Timestamps;baseline_capacity?:Record<string,Item>};
 severe_conditions:{items:Record<string,Item>;timestamps:Timestamps};
 eta?:{duration_seconds:number;duration_min:number;distance_km:number;fetched_at_utc:string}|null;
 reasons:{status:string;message:string;details:{code:string;message:string}[]}[];recommendation_reasons:string[];route_failure_reason?:string}
export interface Result {schema_version:string;recommendations:Hospital[];unmet_conditions:Hospital[];unknown_information:Hospital[];eta_failures:Hospital[];qualified_not_selected:Hospital[];
 counts:Record<string,number>;timing:Record<string,string>;data_context:{is_simulation:boolean;reference_time_utc:string};
 discovery:{stop_reason:string;rounds:{radius_km:number;candidate_count:number}[];requests:{medical:number;eta:number};limit_reached:boolean};notice:string}
export interface Catalog {procedures:{code:string;label:string}[];presets:({id:string;label:string}&Position)[]}
