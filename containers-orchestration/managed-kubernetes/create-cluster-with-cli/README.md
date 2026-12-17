## Create a MKS cluster and its node pool with the ovhcloud CLI

### General information
 - 🔗 [Getting Started with OVHcloud CLI](https://help.ovhcloud.com/csm/en-gb-cli-getting-started?id=kb_article_view&sysparm_article=KB0072707)

### Set up
  - [ovhcloud CLI](https://github.com/ovh/ovhcloud-cli/) CLI installed & configured

### Demo
  - Create a MKS cluster:

```
export CLUSTER_NAME="openbao"
export REGION="GRA9"
export PLAN="free"

CLUSTER_ID=$(ovhcloud cloud mks create --name $CLUSTER_NAME --region $REGION --plan $PLAN | grep -oE '[0-9a-f-]{36}')
```

- Wait for 2–3 minutes for the cluster to be provisioned.

Check the status of the Kubernetes cluster:
```
ovhcloud cloud mks get $CLUSTER_ID
```

- Create the node pool and connect to the cluster

```
export NODEPOOL_NAME="openbao-np"
export NODE_FLAVOR="b3-8"

NP_ID=$(ovhcloud cloud mks nodepool create $CLUSTER_ID --flavor-name $NODE_FLAVOR --name $NODEPOOL_NAME --desired-nodes 3 --min-nodes 2 --max-nodes 3 | grep -oE '[0-9a-f-]{36}')
```

- Wait for 3–4 minutes for the node pool to be provisioned.

Check the status of the node pool:
```
ovhcloud cloud mks nodepool get $CLUSTER_ID $NP_ID
```

- Once the cluster and node pool are ready, generate the Kubernetes configuration:
```
ovhcloud cloud mks kubeconfig generate $CLUSTER_ID > ${CLUSTER_NAME}.yaml
```

- Configure the kubectl CLI with the generated kubeconfig:
```
export KUBECONFIG=$(pwd)/${CLUSTER_NAME}.yaml
```

- Check that the nodes are ready:
```
kubectl get np
kubectl get nodes
```

