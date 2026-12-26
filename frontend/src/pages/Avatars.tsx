// The avatar catalogue: every avatar, what it takes to unlock it, and the player's progress.
// The game server unlocks avatars at the end of a race and the API checks them (rules in
// backend/progression/avatars.py); this page only shows them and sends the player's choice.
// Locked avatars stay visible so players know what to aim for.
import { useEffect, useState } from 'react';
import { Container } from '../components/Layout';
import { Badge, Bar, Button, ButtonLink, Card, ErrorBox, PageTitle, PlayerAvatar, Spinner, cx } from '../components/ui';
import { api, ApiError, type AvatarCard, type AvatarRequirement } from '../lib/api';
import { num } from '../lib/format';
import { useAuth } from '../state/auth';

function RequirementRow({ requirement }: { requirement: AvatarRequirement }) {
  const met = requirement.current >= requirement.target;
  return (
    <li>
      <div className="flex justify-between gap-3 text-xs">
        <span className={met ? 'text-ink' : 'text-muted'}>{requirement.label}</span>
        <span className={cx('font-mono whitespace-nowrap', met ? 'text-ok' : 'text-muted')}>
          {met ? '✓ ' : ''}
          {num(Math.min(requirement.current, requirement.target))} / {num(requirement.target)}
        </span>
      </div>
      <div className="mt-1">
        <Bar value={requirement.current / requirement.target} tone={met ? 'ok' : 'amber'} />
      </div>
    </li>
  );
}

function AvatarTile({ avatar, busy, onEquip }: { avatar: AvatarCard; busy: boolean; onEquip: (code: string | null) => void }) {
  const metCount = avatar.requirements.filter((r) => r.current >= r.target).length;

  // The footer shows the state: Equipped, Unlocked (with an Equip button) or Locked.
  let footer = (
    <>
      <Badge tone="neutral">LOCKED</Badge>
      <span className="text-xs text-dim">
        {metCount} of {avatar.requirements.length} met
      </span>
    </>
  );
  if (avatar.equipped) {
    footer = (
      <>
        <Badge tone="amber">EQUIPPED</Badge>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => onEquip(null)} aria-label={`Unequip ${avatar.name}`}>
          Unequip
        </Button>
      </>
    );
  } else if (avatar.unlocked) {
    footer = (
      <>
        <Badge tone="ok">UNLOCKED</Badge>
        <Button size="sm" variant="primary" disabled={busy} onClick={() => onEquip(avatar.code)} aria-label={`Equip ${avatar.name}`}>
          Equip
        </Button>
      </>
    );
  }

  return (
    <li>
      <Card className={cx('flex h-full flex-col p-4', avatar.equipped && 'border-amber')}>
        <div className="flex items-start gap-3.5">
          {/* Locked avatars are shown in grey: visible, but clearly not earned yet. */}
          <div className={cx(!avatar.unlocked && 'opacity-55 grayscale')}>
            <PlayerAvatar name={avatar.name} avatar={avatar.code} size={64} />
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="text-[15px] font-semibold">{avatar.name}</h2>
            <p className="mt-1 text-[13px] leading-snug text-muted">{avatar.description}</p>
          </div>
        </div>

        <ul className="mt-4 flex flex-col gap-2.5" aria-label={`Requirements for ${avatar.name}`}>
          {avatar.requirements.map((r) => (
            <RequirementRow key={r.label} requirement={r} />
          ))}
        </ul>

        <div className="mt-auto flex min-h-[46px] items-center justify-between gap-3 pt-4">{footer}</div>
      </Card>
    </li>
  );
}

export function Avatars() {
  const { user, setAvatar } = useAuth();
  const [avatars, setAvatars] = useState<AvatarCard[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    let live = true; // ignore the answer if the page was left before it arrived
    api
      .avatars()
      .then((list) => live && setAvatars(list))
      .catch(() => live && setLoadFailed(true));
    return () => {
      live = false;
    };
  }, []);

  async function equip(code: string | null) {
    setSaving(true);
    setSaveError(null);
    try {
      const equipped = await api.equipAvatar(code);
      setAvatars((list) => list && list.map((a) => ({ ...a, equipped: a.code === equipped })));
      setAvatar(equipped);
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : 'Could not save your avatar. Try again.');
    } finally {
      setSaving(false);
    }
  }

  if (loadFailed)
    return (
      <Container>
        <ErrorBox>Could not load the avatars. Try reloading the page.</ErrorBox>
      </Container>
    );
  if (!avatars || !user)
    return (
      <Container>
        <Spinner />
      </Container>
    );

  const unlockedCount = avatars.filter((a) => a.unlocked).length;

  return (
    <Container>
      <PageTitle
        eyebrow="Profile"
        title="Avatars"
        sub={`Earn avatars by racing and levelling up your skills · ${unlockedCount} of ${avatars.length} unlocked`}
        actions={
          <ButtonLink to={`/u/${user.username}`} size="sm">
            Back to profile
          </ButtonLink>
        }
      />
      {saveError && (
        <div className="mt-4">
          <ErrorBox>{saveError}</ErrorBox>
        </div>
      )}
      <ul className="mt-6 mb-8 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        {avatars.map((a) => (
          <AvatarTile key={a.code} avatar={a} busy={saving} onEquip={(code) => void equip(code)} />
        ))}
      </ul>
    </Container>
  );
}
