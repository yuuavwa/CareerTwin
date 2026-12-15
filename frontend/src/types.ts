export interface RecordItem {
 id:string; kind:string; title:string; body:string; visibility:string; status:string; demo:boolean; revision:number;
 data: { [key:string]:any }
}
export interface Evidence { id:string; record_id:string; excerpt:string; location:string; path?:string; commit_sha?:string; start_line?:number; end_line?:number }
export interface GraphNode { id:string; label:string; type:string; record_id:string }
export interface GraphEdge { id:string; source:string; target:string; relation:string; evidence_id:string }
export interface MatchDetail { requirement:string; mandatory:boolean; category:string; evidence:Evidence[]; reason:string; weight:number }
export interface Report { id:string; score:number; mode:string; demo:boolean; disclaimer:string; details:MatchDetail[]; mandatory_covered:number; mandatory_total:number; suggestions:string[] }
