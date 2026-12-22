// The games that have their own profile, each with a "Delete game profile" button, and the question
// asked before a profile is deleted. Same file in Decky Glass and Decky Headphone Surround.
import { ConfirmModal, PanelSectionRow, showModal } from "@decky/ui";
import { ButtonItem } from "./menufocus";
import { useRef, useState } from "react";

export interface GameProfile {
  id: string; // what the plugin stores the profile under
  name: string;
}

const SHORTCUT_APP_TYPE = 1073741824; // Steam's app type of a non-Steam game (shortcut)

// Every game in Steam's library, installed or not (Steam's own stores; not documented by Valve).
function library(): { appid: string; name: string; shortcut: boolean }[] {
  const w = window as any;
  const found = new Map<string, { appid: string; name: string; shortcut: boolean }>();
  const sources = [
    () => w.collectionStore?.allAppsCollection?.allApps,
    () => w.collectionStore?.deckDesktopApps?.allApps,
    () => w.appStore?.allApps,
  ];
  for (const source of sources) {
    try {
      const list = source();
      const items: any[] = Array.isArray(list) ? list : list && typeof list.values === "function" ? [...list.values()] : [];
      for (const o of items) {
        const id = Number(o?.appid);
        if (!Number.isFinite(id) || id === 0) continue;
        const appid = String(id >>> 0);
        found.set(appid, { appid, name: String(o.display_name ?? ""), shortcut: Number(o.app_type) === SHORTCUT_APP_TYPE });
      }
    } catch {
      /* the next source */
    }
  }
  return [...found.values()];
}

// Only games that are installed (installed: the app ids from Steam's library folders). A profile stays
// when its game is uninstalled, but the list does not show it. byName: the profiles are stored under
// the game's name. Without Steam's library nothing can be told apart, and every profile is shown.
export function installedProfiles(profiles: GameProfile[], installed: string[], byName: boolean): GameProfile[] {
  const games = library();
  if (games.length === 0) return profiles;
  const here = new Set(installed);
  return profiles.filter(
    (p) =>
      (!byName && here.has(p.id)) ||
      games.some((g) => (byName ? g.name === p.id : g.appid === p.id) && (g.shortcut || here.has(g.appid))),
  );
}

export function askDelete(title: string, text: string, onDelete: () => void) {
  showModal(
    <ConfirmModal strTitle={title} strDescription={text} strOKButtonText="Delete" strCancelButtonText="Cancel" onOK={onDelete} />,
  );
}

// "Show game profiles": the list is only read when it is opened. A button keeps its place after its
// press ("Profile deleted"): one that goes away loses the focus, and Steam then gives the press to
// another control.
export function GameProfileList({
  load,
  remove,
}: {
  load: () => Promise<GameProfile[]>;
  remove: (p: GameProfile) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [profiles, setProfiles] = useState<GameProfile[] | null>(null);
  const [gone, setGone] = useState<Set<string>>(new Set());
  const working = useRef(false);

  const toggle = async () => {
    if (open) {
      setOpen(false);
      return;
    }
    setGone(new Set());
    setProfiles(null);
    setOpen(true);
    setProfiles(await load().catch(() => []));
  };

  const ask = (p: GameProfile) => {
    if (gone.has(p.id)) return;
    askDelete("Delete game profile?", `The settings of ${p.name} are deleted. The game then uses the global settings.`, async () => {
      if (working.current) return;
      working.current = true;
      try {
        await remove(p);
        setGone((cur) => new Set(cur).add(p.id));
      } finally {
        working.current = false;
      }
    });
  };

  return (
    <>
      <PanelSectionRow>
        <ButtonItem layout="below" onClick={toggle}>
          {open ? "Hide game profiles" : "Show game profiles"}
        </ButtonItem>
      </PanelSectionRow>
      {open && profiles !== null && profiles.length === 0 && (
        <PanelSectionRow>
          <div style={{ fontSize: "12px", opacity: 0.7 }}>No installed game has its own profile.</div>
        </PanelSectionRow>
      )}
      {open &&
        (profiles ?? []).map((p) => (
          <PanelSectionRow key={p.id}>
            <ButtonItem layout="below" label={p.name} onClick={() => ask(p)}>
              {gone.has(p.id) ? "Profile deleted" : "Delete game profile"}
            </ButtonItem>
          </PanelSectionRow>
        ))}
    </>
  );
}
