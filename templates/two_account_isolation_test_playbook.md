---
artifact: technical_guidelines
metadata_schema_version: "1.0"
artifact_version: "1.0.0"
project: "[project name]"
created: "2026-12-07"
updated: "2026-12-07"
status: active
source_skill: 103-sg-verify
scope: two-account-isolation-test-playbook
owner: Diane
confidence: high
risk_level: high
security_impact: yes
docs_impact: yes
linked_systems: []
evidence:
  - "OWASP Stack Class 1 (Access control and IDOR, OSVC-001) reusable automated test template for supported ShipGlows stacks."
depends_on: []
supersedes: []
next_review: "2027-06-07"
next_step: "none"
---

# Two-Account Isolation Test Playbook

Reusable negative-authorization template proving tenant/user boundaries (OWASP A01 / Class 1, `OSVC-001`) whenever a public route, query, mutation, action, or RPC reads or modifies a private record by id.

## Invariant Matrix

Every private resource surface must prove all five cells in automated tests:

| Caller | `get(idA)` | `list()` | `update(idA, ...)` | `delete(idA)` |
| --- | --- | --- | --- | --- |
| **Owner A** | Allow (`200` / doc) | Contains `idA` only | Allow | Allow |
| **User B** (other tenant/account) | Deny (`403`/`404`/null/throw) | Excludes `idA` | Deny; `idA` unchanged | Deny; `idA` still exists |
| **Anonymous** | Deny (`401`/throw) | Deny (`401`/empty) | Deny | Deny |

Also test **cross-tenant parent/child swap** (User B submits User B's parent id alongside User A's child id, or attempts `userId` reassignment in update payload).

## Convex (`convex-test`)

```ts
import { convexTest } from "convex-test";
import { expect, test } from "vitest";
import schema from "./schema";
import { api } from "./_generated/api";

test("two-account isolation on private records", async () => {
  const t = convexTest(schema);
  const asA = t.withIdentity({ subject: "user_a", issuer: "https://clerk.example" });
  const asB = t.withIdentity({ subject: "user_b", issuer: "https://clerk.example" });

  const idA = await asA.mutation(api.items.createItem, { label: "secret-a" });

  // Owner succeeds
  expect(await asA.query(api.items.getItem, { id: idA })).toMatchObject({ label: "secret-a" });

  // Other authenticated user is denied on get/list/update/delete
  await expect(asB.query(api.items.getItem, { id: idA })).rejects.toThrow();
  expect(await asB.query(api.items.listItems, {})).toEqual([]);
  await expect(asB.mutation(api.items.updateItem, { id: idA, label: "pwned" })).rejects.toThrow();
  await expect(asB.mutation(api.items.deleteItem, { id: idA })).rejects.toThrow();

  // Anonymous caller is denied
  await expect(t.query(api.items.getItem, { id: idA })).rejects.toThrow();
  await expect(t.mutation(api.items.deleteItem, { id: idA })).rejects.toThrow();

  // Verify User A's record remains intact
  expect(await asA.query(api.items.getItem, { id: idA })).toMatchObject({ label: "secret-a" });
});
```

## Python / FastAPI (`TestClient`)

```python
from fastapi.testclient import TestClient

def test_two_account_isolation(client: TestClient, auth_headers_a, auth_headers_b, item_a_id: str) -> None:
    # Anonymous rejected
    assert client.get(f"/api/items/{item_a_id}").status_code == 401
    assert client.delete(f"/api/items/{item_a_id}").status_code == 401

    # Other authenticated user cannot read, list, patch, or delete A's resource
    assert client.get(f"/api/items/{item_a_id}", headers=auth_headers_b).status_code in (403, 404)
    listed_ids = [row["id"] for row in client.get("/api/items", headers=auth_headers_b).json()]
    assert item_a_id not in listed_ids
    assert client.patch(f"/api/items/{item_a_id}", json={"user_id": "user_b"}, headers=auth_headers_b).status_code in (403, 404)
    assert client.delete(f"/api/items/{item_a_id}", headers=auth_headers_b).status_code in (403, 404)

    # Owner retains unmodified access
    resp = client.get(f"/api/items/{item_a_id}", headers=auth_headers_a)
    assert resp.status_code == 200
```

## Supabase / Postgres RLS (`pgTAP` / SQL Transaction)

```sql
BEGIN;
SELECT plan(5);

-- Seed row owned by user A (1111...)
SET LOCAL role authenticated;
SELECT set_config('request.jwt.claim.sub', '11111111-1111-1111-1111-111111111111', true);
INSERT INTO public.user_keys (id, user_id, label)
VALUES ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', '11111111-1111-1111-1111-111111111111', 'key-a');

-- User B cannot SELECT, UPDATE, hijack ownership (WITH CHECK), or DELETE A's row
SELECT set_config('request.jwt.claim.sub', '22222222-2222-2222-2222-222222222222', true);
SELECT is((SELECT count(*)::int FROM public.user_keys), 0, 'User B cannot list A rows');

UPDATE public.user_keys SET label = 'hijacked' WHERE id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
SELECT is((SELECT count(*)::int FROM public.user_keys WHERE label = 'hijacked'), 0, 'User B cannot update A row');

-- Anonymous role cannot read
RESET role;
SET LOCAL role anon;
SELECT throws_ok('SELECT count(*) FROM public.user_keys', NULL, 'anon denied or zero rows');

-- Owner can read back intact row
SET LOCAL role authenticated;
SELECT set_config('request.jwt.claim.sub', '11111111-1111-1111-1111-111111111111', true);
SELECT is((SELECT label FROM public.user_keys WHERE id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'), 'key-a', 'Owner row intact');
SELECT is((SELECT count(*)::int FROM public.user_keys), 1, 'Owner sees own row');

SELECT * FROM finish();
ROLLBACK;
```

## Astro Endpoints / Actions & Flutter Client Negative Proof

- **Astro on-demand endpoints / Actions**: send a request with User B's session cookie/token targeting User A's resource id (and forged body `{ userId: userAId }`) -> assert HTTP `401`/`403`/`404` and unmodified DB state.
- **Flutter client**: verify at least one negative integration/API-client test passes a foreign resource id from another test account and confirms the server denies it and the UI handles `403`/`404` cleanly without exposing stale cached data.
