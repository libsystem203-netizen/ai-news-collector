import "server-only";

import { neon } from "@neondatabase/serverless";
import { drizzle } from "drizzle-orm/neon-http";

import * as schema from "./schema";

const url = process.env.DATABASE_URL;
if (!url) {
  throw new Error("DATABASE_URL이 web/.env.local에 설정되지 않았습니다.");
}

export const db = drizzle({ client: neon(url), schema });
