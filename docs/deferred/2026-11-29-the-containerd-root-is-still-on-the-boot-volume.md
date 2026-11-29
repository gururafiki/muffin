# The containerd root is still on the boot volume

Created 2026-11-29 (the item dates from 2026-09-09, Phase 0) · Status: **open, deferred on purpose**

## Why

Docker's `data-root` is `/mnt/data/docker`, but with the containerd image store the images live
under containerd's root, `/var/lib/containerd`, on `/`. That directory was 27 GB at Phase 0. The
boot volume was grown to 95 GB on 2026-09-25, and the free allowance (200 GB) is used, so the next
growth of `/` cannot be bought for free. Rolls fill `/` with image layers, which
`maintenance.yml prune-images` reclaims (5 GB floor). The user's rule is that data lives on the
block volume.

## What to do

1. Plan it as its own change, with a rollback:
   - stop the stack;
   - copy `/var/lib/containerd` to `/mnt/data/containerd`;
   - set `root` in `/etc/containerd/config.toml` (or bind-mount the directory);
   - restart containerd and Docker;
   - verify that every image and volume is present;
   - keep the old directory until a roll and a deploy have passed.
2. Do it in Ansible, never by hand, and outside the run windows. It restarts every container.

## Done when

`du -sh /var/lib/containerd` on `/` is near zero, a roll and a deploy pass, and the old copy is
removed.
