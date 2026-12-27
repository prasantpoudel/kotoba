"use client";
export default function ErrorPage() {
  return (
    <main>
      <h2>Couldn’t load Kotoba.</h2>
      <button type="button" onClick={() => location.reload()}>
        Try again
      </button>
    </main>
  );
}
