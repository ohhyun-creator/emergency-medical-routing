// Dashboard GPS requests must not overwrite newer chat search context.
export function createLocationSearch(locate) {
 let current=null;
 return {
  cancel(){current?.abort();current=null;},
  async run(success,failure,finished){
   current?.abort();const controller=new AbortController();current=controller;
   try{const point=await locate(controller.signal);if(current===controller&&!controller.signal.aborted)success(point);}
   catch(error){if(current===controller&&!controller.signal.aborted)failure(error);}
   finally{if(current===controller){current=null;finished();}}
  },
 };
}
