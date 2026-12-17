## Create a least-privilege IAM local user for OVHcloud KMS and generate its PAT token with the ovhcloud CLI

This example creates an IAM local user that can **only** read, encrypt and decrypt with the service keys of one OVHcloud KMS (OKMS). It does not use the `ADMIN` group.

This is the setup to use when the token is stored somewhere exposed, like a Kubernetes cluster (KMS plugin, External Secrets, an application...). If the token leaks, it can only be used on one KMS, with three actions:

| Action | Usage |
|---|---|
| `okms:apikms:serviceKey/get` | Read the service key metadata |
| `okms:apikms:serviceKey/encrypt` | Encrypt data with a service key |
| `okms:apikms:serviceKey/decrypt` | Decrypt data with a service key |

It cannot create, delete or deactivate keys, manage secrets, or access any other OVHcloud product.

> ⚠️ Compared to the [create-user-and-generate-pat-token-with-cli](../create-user-and-generate-pat-token-with-cli/) example, the user is **not** in the `ADMIN` group: a token from an `ADMIN` user has full access to the whole OVHcloud account.

> 💡 You can reuse this example to create any IAM local user with a restricted policy: change the resource (`--resource`) and the allowed actions (`--allow`) for the product you need.

### General information
 - 🔗 [Getting Started with OVHcloud CLI](https://help.ovhcloud.com/csm/en-gb-cli-getting-started?id=kb_article_view&sysparm_article=KB0072707)
 - 🔗 [How to use IAM policies using the OVHcloud API](https://help.ovhcloud.com/csm/en-gb-iam-policies-api?id=kb_article_view&sysparm_article=KB0059024)
 - 🔗 [Getting started with OVHcloud Key Management Service (KMS)](https://help.ovhcloud.com/csm/en-gb-kms-quick-start?id=kb_article_view&sysparm_article=KB0063362)

### Set up
  - [ovhcloud CLI](https://github.com/ovh/ovhcloud-cli/) installed and configured, with an account allowed to manage IAM users and policies
  - An OVHcloud KMS with at least one service key
  - `jq` and `curl`

### Demo

#### 1. Set the variables

```bash
export KMS_RESTAPI_OKMSID=<your-okms-id>           # ovhcloud okms list
export KMS_RESTAPI_KEY_ID=<your-service-key-id>    # a service key of this KMS
export KMS_USER=kms-encrypt-decrypt-user
```

Get the IAM URN and the REST endpoint of the KMS:

```bash
OKMS_URN=$(ovhcloud okms get $KMS_RESTAPI_OKMSID -o 'iam.urn')
KMS_RESTAPI_ENDPOINT=$(ovhcloud okms get $KMS_RESTAPI_OKMSID -o 'restEndpoint')

echo $OKMS_URN       # urn:v1:eu:resource:okms:<okms-id>
echo $KMS_RESTAPI_ENDPOINT  # https://<region>.okms.ovh.net
```

#### 2. Create a non-admin IAM local user

Use the `UNPRIVILEGED` group: by default, the user has no rights on the account. Its only permissions come from the IAM policies attached to it.

```bash
ovhcloud iam user create \
  --login $KMS_USER \
  --group UNPRIVILEGED \
  --type USER \
  --description "Least-privilege user for KMS $KMS_RESTAPI_OKMSID (serviceKey get/encrypt/decrypt only)" \
  --password '<a-strong-password>' \
  --email <an-email-you-own>
```

Get the IAM URN of the user:

```bash
USER_URN=$(ovhcloud iam user get $KMS_USER -o 'urn')

echo $USER_URN  # urn:v1:eu:identity:user:<nic-handle>/kms-encrypt-decrypt-user
```

#### 3. Create an IAM policy limited to the KMS service key actions

The policy links the user (identity), the KMS (resource) and the 3 allowed actions:

```bash
ovhcloud iam policy create \
  --name kms-encrypt-decrypt-$KMS_RESTAPI_OKMSID \
  --description "Allow $KMS_USER to get, encrypt and decrypt with the service keys of KMS $KMS_RESTAPI_OKMSID" \
  --identity $USER_URN \
  --resource $OKMS_URN \
  --allow 'okms:apikms:serviceKey/get' \
  --allow 'okms:apikms:serviceKey/encrypt' \
  --allow 'okms:apikms:serviceKey/decrypt'
```

Check the policy:

```bash
ovhcloud iam policy list
ovhcloud iam policy get <policy-id>
```

> 💡 You can also set an expiration date on the policy with `--expiredAt` (RFC3339 format).

#### 4. Generate a PAT token for the user

```bash
PAT_TOKEN=$(ovhcloud iam user token create $KMS_USER \
  --name pat-kms-$KMS_RESTAPI_OKMSID \
  --description "PAT for KMS $KMS_RESTAPI_OKMSID (serviceKey get/encrypt/decrypt only)" \
  --expiresIn 7776000 \
  -o 'details.token')

echo $PAT_TOKEN
```

`--expiresIn 7776000` makes the token expire after 90 days. Rotate it before it expires.

Note: If `PAT_TOKEN` is empty or you get `unknown parameter details.token`, the token creation failed (for example, a token with the same name already exists). Run the command without `-o 'details.token'` to see the error message.

### Test the permissions

The PAT token is sent to the KMS REST API as a `Bearer` token.

✅ **Allowed**: get the service key:

```bash
curl -s -H "Authorization: Bearer $PAT_TOKEN" \
  "$KMS_RESTAPI_ENDPOINT/api/$KMS_RESTAPI_OKMSID/v1/servicekey/$KMS_RESTAPI_KEY_ID" | jq
```

✅ **Allowed**: encrypt:

```bash
CIPHERTEXT=$(curl -s -X POST \
  -H "Authorization: Bearer $PAT_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"plaintext\": \"$(echo -n 'Hello KMS' | base64)\", \"context\": \"demo\"}" \
  "$KMS_RESTAPI_ENDPOINT/api/$KMS_RESTAPI_OKMSID/v1/servicekey/$KMS_RESTAPI_KEY_ID/encrypt" | jq -r .ciphertext)

echo $CIPHERTEXT
```

✅ **Allowed**: decrypt:

```bash
curl -s -X POST \
  -H "Authorization: Bearer $PAT_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"ciphertext\": \"$CIPHERTEXT\", \"context\": \"demo\"}" \
  "$KMS_RESTAPI_ENDPOINT/api/$KMS_RESTAPI_OKMSID/v1/servicekey/$KMS_RESTAPI_KEY_ID/decrypt" | jq -r .plaintext | base64 -d
# Hello KMS
```

🎉 The token can only get, encrypt and decrypt with the service keys of this KMS.

### Clean up

```bash
ovhcloud iam user token delete $KMS_USER pat-kms-$KMS_RESTAPI_OKMSID
ovhcloud iam policy delete <policy-id>
ovhcloud iam user delete $KMS_USER
```
