const development = process.env.NODE_ENV === "development";

export default {
  output: process.env.KOTOBA_STATIC === "1" ? "export" : "standalone",
  devIndicators: false,
  rewrites: development
    ? async () => [
        {
          source: "/api/:path*",
          destination: "http://127.0.0.1:8000/api/:path*",
        },
      ]
    : undefined,
};
