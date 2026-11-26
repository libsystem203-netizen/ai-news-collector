export type Article = {
  url: string;
  source: string;
  title: string;
  title_en: string;
  summary: string;
  summarized: boolean;
  category: string;
  published: number;
  notion_saved: boolean;
  notion_url: string;
};

export type Category = { id: number; name: string; description: string };
export type Feed = { id: number; name: string; url: string };

export type NewsData = {
  summarizer: boolean;
  notion: boolean;
  categories: Category[];
  feeds: Feed[];
  articles: Article[];
};

export const UNCLASSIFIED = "미분류";
