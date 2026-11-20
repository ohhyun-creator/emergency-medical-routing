import {useEffect,useRef} from 'react';
import {createLocationSearch} from '../lib/location-search.mjs';
import {getNearbyLocation} from './dashboard-data';
export default function useLocationSearch(){
 const task=useRef<ReturnType<typeof createLocationSearch>|null>(null);
 if(!task.current)task.current=createLocationSearch(getNearbyLocation);
 useEffect(()=>()=>task.current?.cancel(),[]);
 return task.current;
}
