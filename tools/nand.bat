scp -r -o StrictHostKeyChecking=no nanda root@169.254.215.100:/dev/nanda
scp -r -o StrictHostKeyChecking=no nandc root@169.254.215.100:/dev/nandc
scp -r -o StrictHostKeyChecking=no nandd root@169.254.215.100:/dev/nandd
scp -r -o StrictHostKeyChecking=no nande root@169.254.215.100:/dev/nande
scp -r -o StrictHostKeyChecking=no nandh root@169.254.215.100:/dev/nandh

ssh -o StrictHostKeyChecking=no root@169.254.215.100 "dd if=/dev/nandh" | dd of=nandh