// Neon에 이미 있는 테이블의 정의다. 테이블은 백엔드의 db.py가 만든다.
// 구조를 바꿀 때는 db.py와 이 파일을 함께 고친다.
import { bigint, index, integer, pgTable, text, unique } from "drizzle-orm/pg-core";

export const articles = pgTable(
  "articles",
  {
    url: text().primaryKey(),
    source: text().notNull(),
    titleEn: text("title_en").notNull(),
    contentEn: text("content_en").notNull().default(""),
    published: bigint({ mode: "number" }).notNull(), // Unix 초
    titleKo: text("title_ko"),
    summaryKo: text("summary_ko"),
    category: text(),
    author: text().notNull().default(""), // 원문 작성자
  },
  (t) => [index("idx_published").on(t.published.desc())],
);

export const categories = pgTable(
  "categories",
  {
    id: integer().primaryKey().generatedByDefaultAsIdentity(),
    name: text().notNull(),
    description: text().notNull().default(""),
    position: integer().notNull().default(0),
  },
  (t) => [unique("categories_name_key").on(t.name)],
);

export const feeds = pgTable(
  "feeds",
  {
    id: integer().primaryKey().generatedByDefaultAsIdentity(),
    name: text().notNull(),
    url: text().notNull(),
    position: integer().notNull().default(0),
  },
  (t) => [unique("feeds_name_key").on(t.name), unique("feeds_url_key").on(t.url)],
);

export const notionSaves = pgTable("notion_saves", {
  url: text().primaryKey(),
  pageUrl: text("page_url").notNull().default(""),
  saved: bigint({ mode: "number" }).notNull(), // Unix 초
});
