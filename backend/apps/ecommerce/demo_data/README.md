# Local storefront UI fixtures

Run from `backend/` after the existing demo tenant is provisioned:

```sh
docker compose -f docker-compose.local.yml exec backend python manage.py seed_demo_storefront
```

Requires `DEBUG=True` and `SEED_DEMO_TENANT=1`. Only targets the configured
`DEMO_TENANT_SUBDOMAIN` (default `demo`); never provisions tenants or changes login credentials.

Contains 20 products, six curated categories, eight featured products, three
clearly labeled fictional reviews, and landing-page copy. Two products start
sold out; two start with low stock. Long titles, varied prices, and descriptions
support responsive layout, sorting, filtering, and cart testing. No orders or
payments are created. Review accounts have unusable passwords and reserved
`example.invalid` emails.

Images are bundled locally and copied to tenant-specific media paths. No network
is needed to rerun the seed. Sample product imagery comes from the
[DummyJSON product test dataset](https://dummyjson.com/docs/products); the exact
source URLs and product IDs are recorded in `catalog.json`. Descriptions and
sample prices are written for this demo. Images illustrate sample fixtures,
not merchant inventory or verified product claims.

Reruns reuse SKUs, categories, and review accounts. They do not refill stock,
reset prices, replace existing product images, or overwrite landing copy after
initial setup. The original rice/oil/water sample records receive images and
curated categories. Existing unrelated records are preserved.
