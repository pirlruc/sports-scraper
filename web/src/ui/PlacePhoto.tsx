/** The photo of the town of a race, or a drawing in the colour of its type. */
import type { EventSummary } from "../api/client.ts";
import { PHOTO_HEIGHT, PHOTO_WIDTH, placePhoto } from "../places/photos.ts";
import { TypeIcon } from "./Badges.tsx";
import { typeClass } from "./tones.ts";

type Props = Pick<EventSummary, "event_type" | "municipality"> & {
  /** The first photos of a page are on the screen at once. */
  eager?: boolean;
};

/** The text beside it names the town, so the photo adds nothing for a screen reader. */
export function PlacePhoto({ event_type, municipality, eager = false }: Props) {
  const src = placePhoto(municipality);
  if (src === null) {
    return <Hills code={event_type} />;
  }
  return (
    <img
      data-testid="place-photo"
      src={src}
      alt=""
      width={PHOTO_WIDTH}
      height={PHOTO_HEIGHT}
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      className="size-full bg-strong object-cover"
    />
  );
}

function Hills({ code }: { code: EventSummary["event_type"] }) {
  return (
    <div
      data-testid="place-drawing"
      className={`${typeClass(code)} relative size-full overflow-hidden bg-[color-mix(in_srgb,var(--type)_14%,var(--surface))]`}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 480 320"
        preserveAspectRatio="xMidYMax slice"
        className="size-full fill-(--type)"
      >
        <path opacity="0.25" d="M0 230 110 120l70 70 90-110 110 130 100-70v190H0Z" />
        <path opacity="0.45" d="M0 270 90 210l90 50 120-90 180 100v60H0Z" />
      </svg>
      <span className="absolute top-3 right-3 rounded-full bg-surface p-2">
        <TypeIcon code={code} />
      </span>
    </div>
  );
}
