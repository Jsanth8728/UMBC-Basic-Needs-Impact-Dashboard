import { useEffect, useRef, useState } from "react";

const dateLabel = value => new Date(`${value}T00:00:00Z`).toLocaleDateString("en-US", {
  month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
});

export default function StudentStories({ stories, departments, emptyMessage = "No stories." }) {
  const track = useRef(null);
  const [edges, setEdges] = useState({ start: true, end: true });
  function updateEdges() {
    const element = track.current;
    if (element) setEdges({ start: element.scrollLeft <= 1, end: element.scrollLeft + element.clientWidth >= element.scrollWidth - 1 });
  }
  useEffect(() => {
    const element = track.current;
    element.scrollLeft = 0;
    updateEdges();
    const observer = new ResizeObserver(updateEdges);
    observer.observe(element);
    return () => observer.disconnect();
  }, [stories]);
  function scroll(direction) {
    const element = track.current;
    const card = element.querySelector("figure");
    const step = card ? card.getBoundingClientRect().width + parseFloat(getComputedStyle(element).gap) : element.clientWidth;
    element.scrollBy({ left: direction * step, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }
  return <section className="dashboard-panel stories-panel" aria-labelledby="stories-title">
    <div className="dashboard-panel-heading">
      <h2 id="stories-title">Student stories</h2>
      {stories.length > 1 && <div className="story-controls">
        <button className="dashboard-button" type="button" aria-label="Previous student stories" aria-controls="student-stories" disabled={edges.start} onClick={() => scroll(-1)}>←</button>
        <button className="dashboard-button" type="button" aria-label="Next student stories" aria-controls="student-stories" disabled={edges.end} onClick={() => scroll(1)}>→</button>
      </div>}
    </div>
    <div id="student-stories" className="dashboard-stories" ref={track} onScroll={updateEdges}
      role="region" aria-label="Student stories" tabIndex={stories.length ? 0 : undefined}>
      {stories.length ? stories.map(story => <figure key={story.id}>
        <span className="story-quote-mark" aria-hidden="true">“</span>
        <blockquote>{story.quote}</blockquote>
        <figcaption><strong>{story.attribution}</strong>
          <span>{departments.find(department => department.id === story.departmentId)?.name}</span>
          <time dateTime={story.date}>{dateLabel(story.date)}</time>
        </figcaption>
      </figure>) : <p className="stories-empty">{emptyMessage}</p>}
    </div>
  </section>;
}
