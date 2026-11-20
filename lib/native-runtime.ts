export type NativeRuntime = {
  platform: string;
  watchCrew: (success: PositionCallback, failure: PositionErrorCallback) => () => void;
  openNavigation: (destination: { name: string; lat: number; lon: number }) => Promise<void>;
};
declare global { interface Window { goldentimeApp?: NativeRuntime } }
export const nativeRuntime = () => typeof window !== 'undefined' ? window.goldentimeApp : undefined;
