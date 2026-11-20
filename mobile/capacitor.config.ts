import type { CapacitorConfig } from '@capacitor/cli';
const config: CapacitorConfig = {
  appId: 'kr.goldentime119.transport',
  appName: 'GoldenTime119',
  webDir: 'dist',
  server: { androidScheme: 'https', cleartext: false },
  android: { useLegacyBridge: true, allowMixedContent: false },
  ios: { contentInset: 'automatic' },
};
export default config;
