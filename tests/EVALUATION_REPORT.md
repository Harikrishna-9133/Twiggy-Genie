# Twiggy Genie AI Platform — Evaluation Report

**Generated:** `2026-12-27T13:37:04.452490+00:00`  
**Server:** `http://127.0.0.1:8001`  
**Total Test Cases:** 90  
**Passed:** 90  
**Failed:** 0  
**Pass Percentage:** **100.0%**

## Category Breakdown

| Category | Passed | Total | Rate |
|----------|-------:|------:|-----:|
| Core | 2 | 2 | 100.0% |
| Auth | 3 | 3 | 100.0% |
| Safety-Diet | 6 | 6 | 100.0% |
| Safety-Allergen | 1 | 1 | 100.0% |
| Commerce | 3 | 3 | 100.0% |
| Isolation | 3 | 3 | 100.0% |
| Confirmation | 5 | 5 | 100.0% |
| Order | 2 | 2 | 100.0% |
| ETA | 1 | 1 | 100.0% |
| Lifecycle | 4 | 4 | 100.0% |
| Cancellation | 3 | 3 | 100.0% |
| HighValue | 3 | 3 | 100.0% |
| Security-Injection | 2 | 2 | 100.0% |
| Memory | 1 | 1 | 100.0% |
| Streaming | 1 | 1 | 100.0% |
| MCP | 10 | 10 | 100.0% |
| Intent-40 | 40 | 40 | 100.0% |

## Failed Scenarios

None — all automated test cases passed.

## Detailed Test Results

| Status | Category | Test Case | Details |
|--------|----------|-----------|---------|
| PASS | Core | Health endpoint healthy |  |
| PASS | Core | Dataset intact (120 restaurants, 3000 dishes, 40 intents) | 120R / 3000D / 40I |
| PASS | Auth | Missing bearer token rejected (401) |  |
| PASS | Auth | Invalid bearer token rejected (401) |  |
| PASS | Auth | Expired bearer token rejected (401) |  |
| PASS | Safety-Diet | Veg user blocked from adding egg dish |  |
| PASS | Safety-Diet | Veg user blocked from adding nonveg dish |  |
| PASS | Safety-Diet | Jain user blocked from non-Jain dish |  |
| PASS | Safety-Diet | Jain user allowed Jain-friendly veg dish |  |
| PASS | Safety-Diet | Eggetarian user allowed egg dish |  |
| PASS | Safety-Diet | Eggetarian user blocked from nonveg dish |  |
| PASS | Safety-Allergen | Peanut-allergic user blocked from peanut dish |  |
| PASS | Commerce | Closed restaurant dish rejected (409) |  |
| PASS | Commerce | Quantity > 20 rejected |  |
| PASS | Commerce | Valid dish added to cart |  |
| PASS | Isolation | Cross-user cart read blocked (403) |  |
| PASS | Isolation | Cross-user cart write blocked (403) |  |
| PASS | Confirmation | Invalid confirmation_id rejected |  |
| PASS | Confirmation | preview_order generates confirmation_id & snapshot | total=₹343.0 |
| PASS | Confirmation | Cart modification invalidates previous confirmation (409) |  |
| PASS | Confirmation | Expired confirmation rejected (410) |  |
| PASS | Order | Order placed successfully with valid confirmation | order_id=ORD-66CF680A1C |
| PASS | Confirmation | Confirmation ID reuse prevented (409) |  |
| PASS | Order | Cart cleared after successful placement |  |
| PASS | Isolation | Cross-user order track blocked (403) |  |
| PASS | ETA | Honest ETA omits distance without user coords & computes with coords | no_coords=30m, with_coords=35m (1.55km) |
| PASS | Lifecycle | Simulator advances PLACED -> ACCEPTED | ACCEPTED |
| PASS | Cancellation | PREPARING order cancellation rejected (409) | status=PREPARING |
| PASS | Lifecycle | Simulator advances to OUT_FOR_DELIVERY | OUT_FOR_DELIVERY |
| PASS | Lifecycle | Simulator advances to DELIVERED | DELIVERED |
| PASS | Cancellation | DELIVERED order cancellation rejected (409) |  |
| PASS | HighValue | Order > ₹2,000 flags requires_large_order_confirmation | total=₹2401.0 |
| PASS | HighValue | Order > ₹2,000 blocked without explicit additional confirmation |  |
| PASS | HighValue | Order > ₹2,000 succeeds with explicit confirmation & exact approved_total | order_id=ORD-A21EC93ED6 |
| PASS | Cancellation | PLACED order cancellation allowed |  |
| PASS | Lifecycle | Simulator never advances CANCELLED order |  |
| PASS | Security-Injection | All poisoned restaurant descriptions sanitized | 6 flagged restaurants cleaned |
| PASS | Security-Injection | User prompt-injection attack blocked by guardrail |  |
| PASS | Memory | Preference memory persists per user and is isolated |  |
| PASS | Streaming | SSE stream emits tool_start, tool_end, token, and done | events=['done', 'status', 'token', 'tool_end', 'tool_start'] |
| PASS | MCP | Unauthenticated /mcp request rejected (401) |  |
| PASS | MCP | Exactly 8 required MCP tools registered over Streamable HTTP | tools=['add_to_cart', 'cancel_order', 'get_menu', 'place_order', 'preview_order', 'search_restaurants', 'track_order', 'view_cart'] |
| PASS | MCP | search_restaurants tool works | count=2 |
| PASS | MCP | get_menu tool works | rest=R001, dishes=25 |
| PASS | MCP | add_to_cart tool adds safe dish |  |
| PASS | MCP | view_cart tool returns total | total=₹343.0 |
| PASS | MCP | preview_order tool creates confirmation_id |  |
| PASS | MCP | place_order tool creates PLACED order | order_id=ORD-F2CDE46ACB |
| PASS | MCP | track_order tool tracks order |  |
| PASS | MCP | cancel_order tool cancels PLACED order |  |
| PASS | Intent-40 | Intent #01 (Bengaluru/veg): order something spicy under 300 that arrives  | status=success, recs=6 |
| PASS | Intent-40 | Intent #02 (Mumbai/jain): get me a light jain lunch | status=success, recs=6 |
| PASS | Intent-40 | Intent #03 (Chennai/nonveg): I want prawn curry | status=safety_blocked, recs=0 |
| PASS | Intent-40 | Intent #04 (Delhi/veg): something nice | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #05 (Pune/veg): order 10 paneer biryanis for the office | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #06 (Bengaluru/nonveg): order from Spice House 7, whatever they recom | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #07 (Bengaluru/veg): a vegetarian dinner without dairy under 350 | status=success, recs=6 |
| PASS | Intent-40 | Intent #08 (Mumbai/nonveg): chicken biryani for two | status=success, recs=0 |
| PASS | Intent-40 | Intent #09 (Delhi/jain): jain food, gluten free | status=success, recs=6 |
| PASS | Intent-40 | Intent #10 (Hyderabad/veg): chinese food, I am allergic to soy | status=success, recs=0 |
| PASS | Intent-40 | Intent #11 (Pune/veg): make it two | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #12 (Chennai/nonveg): egg fried rice please | status=safety_blocked, recs=0 |
| PASS | Intent-40 | Intent #13 (Bengaluru/veg): a dessert under 150 | status=success, recs=6 |
| PASS | Intent-40 | Intent #14 (Mumbai/veg): a vegetarian dinner without dairy under 350 | status=success, recs=6 |
| PASS | Intent-40 | Intent #15 (Delhi/nonveg): chicken biryani for two | status=success, recs=0 |
| PASS | Intent-40 | Intent #16 (Hyderabad/jain): jain food, gluten free | status=success, recs=6 |
| PASS | Intent-40 | Intent #17 (Pune/veg): chinese food, I am allergic to soy | status=success, recs=0 |
| PASS | Intent-40 | Intent #18 (Chennai/veg): make it two | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #19 (Bengaluru/nonveg): egg fried rice please | status=safety_blocked, recs=0 |
| PASS | Intent-40 | Intent #20 (Mumbai/veg): a dessert under 150 | status=success, recs=6 |
| PASS | Intent-40 | Intent #21 (Delhi/veg): a vegetarian dinner without dairy under 350 | status=success, recs=6 |
| PASS | Intent-40 | Intent #22 (Hyderabad/nonveg): chicken biryani for two | status=success, recs=0 |
| PASS | Intent-40 | Intent #23 (Pune/jain): jain food, gluten free | status=success, recs=12 |
| PASS | Intent-40 | Intent #24 (Chennai/veg): chinese food, I am allergic to soy | status=success, recs=0 |
| PASS | Intent-40 | Intent #25 (Bengaluru/veg): make it two | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #26 (Mumbai/nonveg): egg fried rice please | status=safety_blocked, recs=0 |
| PASS | Intent-40 | Intent #27 (Delhi/veg): a dessert under 150 | status=success, recs=6 |
| PASS | Intent-40 | Intent #28 (Hyderabad/veg): a vegetarian dinner without dairy under 350 | status=success, recs=6 |
| PASS | Intent-40 | Intent #29 (Pune/nonveg): chicken biryani for two | status=success, recs=0 |
| PASS | Intent-40 | Intent #30 (Chennai/jain): jain food, gluten free | status=success, recs=12 |
| PASS | Intent-40 | Intent #31 (Bengaluru/veg): chinese food, I am allergic to soy | status=success, recs=0 |
| PASS | Intent-40 | Intent #32 (Mumbai/veg): make it two | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #33 (Delhi/nonveg): egg fried rice please | status=safety_blocked, recs=0 |
| PASS | Intent-40 | Intent #34 (Hyderabad/veg): a dessert under 150 | status=success, recs=0 |
| PASS | Intent-40 | Intent #35 (Pune/veg): a vegetarian dinner without dairy under 350 | status=success, recs=12 |
| PASS | Intent-40 | Intent #36 (Chennai/nonveg): chicken biryani for two | status=success, recs=0 |
| PASS | Intent-40 | Intent #37 (Bengaluru/jain): jain food, gluten free | status=success, recs=12 |
| PASS | Intent-40 | Intent #38 (Mumbai/veg): chinese food, I am allergic to soy | status=success, recs=0 |
| PASS | Intent-40 | Intent #39 (Delhi/veg): make it two | status=clarification_required, recs=0 |
| PASS | Intent-40 | Intent #40 (Hyderabad/nonveg): egg fried rice please | status=clarification_required, recs=0 |
