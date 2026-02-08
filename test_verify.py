"""Quick test for opportunity detection"""
from verifier import verify_url

test_urls = [
    "https://www.quora.com/",
    "https://www.reddit.com/",
]

for url in test_urls:
    result = verify_url(url)
    print(f"URL: {result['url'][:45]}")
    print(f"  Opportunity: {result['opportunity']}")
    print(f"  Signup: {result['has_signup']}, Submit: {result['has_submission']}, Write: {result['has_write_for_us']}")
    print(f"  Notes: {result['notes']}")
    print()
