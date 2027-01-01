import { ExternalLink } from "lucide-react";

// The video importer stores each capture as a timestamped watch URL.
export function VideoSources({ sources = [] }: { sources?: string[] }) {
  const links = Array.from(new Set(sources)).flatMap((href) => {
    const match =
      /^https:\/\/www\.youtube\.com\/watch\?v=([\w-]{11})&t=(\d{1,9})s$/.exec(
        href,
      );
    if (!match) return [];
    const seconds = Number(match[2]);
    const time = [Math.floor(seconds / 60) % 60, seconds % 60]
      .map((n) => String(n).padStart(2, "0"))
      .join(":");
    return [
      {
        href,
        time: seconds >= 3600 ? Math.floor(seconds / 3600) + ":" + time : time,
      },
    ];
  });
  if (!links.length) return null;
  return (
    <div className="video-sources">
      {links.map(({ href, time }, index) => (
        <a key={href} href={href} target="_blank" rel="noopener noreferrer">
          YouTube{links.length > 1 ? " " + (index + 1) : ""} · {time}
          <ExternalLink size={14} aria-hidden="true" />
        </a>
      ))}
    </div>
  );
}
