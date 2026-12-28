---
name: large-files
description: Bring a production file back under the 200-line limit, or stop it growing, by fixing its design instead of squeezing it. Use whenever a change makes a file over 200 lines (not counting package and import lines) grow, before telling the user a file has no room for a change, when the PR gate or fileSizeRatchet flags a file, or when the user asks why a file is large or how to split it. Removes duplication first, then groups operations by entity, then splits reads from writes, and lands the cleanup in the same PR.
---

# Large files

A file grows past 200 lines because the same knowledge lives in it twice, or because it holds operations of more
than one entity. The fix is the design, not the line count. Load the `design` skill's diagnose-before-patch step first and follow it: this
skill is its procedure for a file that is too large.

Count lines the way the review script checks do:

```bash
grep -vcE '^(package|import) ' <file>                          # now
git show origin/main:<file> | grep -vcE '^(package|import) '   # baseline on main
```

## Never

- Compact code, join lines or trim comments to make room.
- Raise `config/file-size-baseline.txt`.
- Split off a helper only to meet the limit: a pass-through wrapper, a class named for the limit, or a method
  moved to whichever class already has the dependency. A split follows a real boundary or it does not happen.
- Change behaviour while restructuring. Tests move with the code and keep passing unchanged.

## 1. Remove duplication

Inventory every copy with `file:method`, inside the file and across the codebase. Look for:

- **Two methods doing one job.** The same load, map and filter written twice with a different ending (one stops
  at the first offender, the other collects all). Keep one, and let both callers use it.
- **The same read returned twice, once as the model and once as the API type.** `getSavedAddresses` (returns
  `Address`) beside `findSavedAddresses` (returns `AddressResponse`) over one repository call. Keep
  the model method; the controller builds the API type through its mapper.
- **A check the caller already made.** After `access.authorize(...)` settled ownership, a `company_id` filter in
  the SQL, a `findByIdAndCompanyId`, or a `rows == 0 -> 404` that only a concurrent change can reach.
- **A re-read of what was just loaded.** The authorized record re-fetched by id, or a lock read whose result the
  check already returned. Reuse the loaded model.
- **Hand-rolled code an existing helper covers.** Grep for it (`PaginationUtils`, `CursorUtils`, a mapper, a
  model method) before keeping it. When no helper exists and the same block sits in many files, note it as its
  own follow-up instead of growing this change.
- **A rule outside the model whose data it reads.** The same refusal written in several services
  (`file.rejection().ifPresent(...)`) is one method on the model (`file.requireUsable()`).
- **Dead code**, whether or not this change made it so: an unused method, field, import or branch, and a branch
  that never changes the result (an `if (list.isEmpty()) return List.of();` before a stream that already returns
  an empty list).

Remove each, re-count, and stop here if the file is at or below its limit.

## 2. Group by entity

List each public method with the dependencies it uses. Methods that share no dependencies with the rest, or that
act on a different entity (members of a group, the merge of two shipments, the refunds of an order), are another
service. Move that group to the entity's own service, an interface and `Impl` as for any service seam, and point
the controller at it. Things that change together stay together; one aggregate keeps one service.

Example: `ShipmentServiceImpl` renames a shipment with the shipment repository and mapper, and merges shipments with the line,
move and suggestion repositories. Merge is its own service.

Re-count. Stop if every file is within its limit.

## 3. Split reads from writes

When one entity's service is still too large, put its queries in `XReadService` and keep its changes in
`XService`, as `ShipmentReadService` and `ShipmentService` already do. Shared private helpers go with the side
that uses them; one used by both is a sign it belongs on the model.

Re-count. Stop if every file is within its limit.

## 4. Still over the limit

Do not ask the user. Take the next cohesive part out along a real boundary (a rule onto its model, a mapping into the
mapper, one operation with its own dependencies into its own service) and re-count, until the file is within its limit.

When no real boundary is left, keep the file at or below its size on `main` and go on. The PR description says, in
one line each: the count on `main` and now, what was moved, and why the rest belongs together. A file with no
boundary left that would still end larger than on `main` goes to the user, because it may never grow.

## Where the work lands

In the same PR as the change, without asking the user. The cleanup goes in its own commits before the feature's, with no
behaviour change, so a reviewer can read the two apart. Clean up only the files this change touches. The PR
description lists each one as before → after.
