declare namespace Cloudflare {
  interface Env {
    OPENAI_API_KEY?: string;
    OPENAI_MODEL?: string;
    NEMC_SERVICE_KEY?: string;
    KAKAO_REST_API_KEY?: string;
    KAKAO_JAVASCRIPT_KEY?: string;
    DB?: D1Database;
    BUCKET?: R2Bucket;
  }
}
